# Standard library imports
import asyncio, socket
import base64
import datetime
import os
import traceback
from pprint import pformat

# Third-party library imports
from asyncua import Client, ua
from asyncua.ua.relative_path import RelativePathFormatter
from asyncua.tools import endpoint_to_strings
from asyncua.common.node import Node
from asyncua.common.ua_utils import get_base_data_type
from pydantic import ValidationError
from asyncua.ua.status_codes import get_name_and_doc
# Local application imports
from app.core.config import settings
from transpara import tlogging
from transpara.internal.output_tstore import OutputTStore

# Typing imports
from typing import Any, List, Dict, Optional

from app.core.operation_mode import ConnectionState, OperationMode
from app.schemas import MonitoredItem, TEnum, UserIdentityType
import logging
# Configure logging levels
logging.getLogger('asyncua').setLevel(logging.WARNING)
logger = tlogging.get_logger(__name__)

# =======================================================================
# ============== ENUM LOGIC (New Class) =================================
# =======================================================================
class OpcUaEnumerationsManager:
    """
      A manager that:
      1. Detects enumerations from OPC UA nodes,
      2. Builds and caches TEnum objects,
      3. (Optionally) syncs them with Tstore or other systems.
    Pythonic manager that detects and caches OPC UA enumerations,
    then creates them in Tstore if they are new.
    """

    def __init__(self):
        # We'll store enumerations keyed by their 'name' or 'id', your choice.
        self._enum_list: Dict[str, TEnum] = {}
        # Possibly track the last update time, etc.
        self._last_update = None

    def get_cached_enum(self, enum_name: str) -> TEnum:
        """
        Returns the TEnum if we've cached it by name, else None.
        """
        return self._enum_list.get(enum_name)
    
    def get_cached_enum_by_id(self, enum_id: int) -> TEnum:
        """
        Returns the TEnum if we've cached it by id, else None.
        """
        return self._enum_list.get(enum_id)

    def add_to_cache(self, t_enum: TEnum):
        """
        Adds a TEnum to our cache, if it's not already there.
        """
        if not t_enum.name:
            logger.warning("TEnum has no name; cannot cache.")
            return
        
        if t_enum.name not in self._enum_list:
            self._enum_list[t_enum.name] = t_enum
            logger.info(f"Cached new enumeration: {t_enum.name}")
        else:
            logger.info(f"Enumeration {t_enum.name} already cached.")
            
    async def read_enum_values(self, node: Node) -> Optional[TEnum]:
        """
        Builds a TEnum from a single OPC UA enumeration node.
        Returns None if something fails or if the node is not an enum.
        
        This function covers several scenarios:
        1. Read the DataTypeDefinition attribute (OPC UA 1.04+ standard).
        2. If available, extract mapping from an EnumDefinition (using EnumValues or EnumStrings).
        3. Fallback: Check DataType node properties for "EnumStrings" or "EnumValues".
        4. Fallback: Check Variable node properties for "EnumStrings" or "EnumValues".
        
        Args:
            node: An OPC UA Variable node.
            
        Returns:
            TEnum object with enum id, name, and states mapping; or None if not found.
        """
        mapping = None

        # Step 1: Retrieve the DataType node from the Variable node
        try:
            data_type_node_id = await node.read_data_type()  # Get NodeId of the DataType
            data_type_node = Node(node.session, data_type_node_id)
        except Exception as e:
            logger.warning(f"Failed to retrieve DataType node: {e}")
            data_type_node = None

        # Step 2: Attempt to retrieve enum mapping from DataTypeDefinition (OPC UA 1.04+)
        if data_type_node:
            try:
                data_type_def = await data_type_node.read_data_type_definition()
                logger.tdebug(f"DataTypeDefinition: {data_type_def}")
                # Check if the definition is of type EnumDefinition
                if isinstance(data_type_def, ua.EnumDefinition):
                    # Prefer EnumValues if available
                    if hasattr(data_type_def, 'EnumValues') and data_type_def.EnumValues:
                        mapping = {ev.Value: ev.DisplayName.Text for ev in data_type_def.EnumValues}
                    # Otherwise, try EnumStrings (mapping indices to text)
                    elif hasattr(data_type_def, 'EnumStrings') and data_type_def.EnumStrings:
                        mapping = {i: lt.Text for i, lt in enumerate(data_type_def.EnumStrings)}
            except Exception as e:
                logger.tdebug(f"DataTypeDefinition not available or extraction failed: {e}")

            # Step 3: If mapping not yet found, check properties of the DataType node
            if mapping is None:
                try:
                    children = await data_type_node.get_children()
                    for child in children:
                        try:
                            browse_name = await child.read_browse_name()
                            if browse_name.Name in ("EnumStrings", "EnumValues"):
                                child_val = await child.read_value()
                                if browse_name.Name == "EnumStrings" and isinstance(child_val, list):
                                    mapping = {i: lt.Text for i, lt in enumerate(child_val)}
                                    break
                                elif browse_name.Name == "EnumValues" and isinstance(child_val, list):
                                    mapping = {ev.Value: ev.DisplayName.Text for ev in child_val}
                                    break
                        except Exception as inner_e:
                            logger.tdebug(f"Failed to read browse name for a child node: {inner_e}")
                except Exception as e:
                    logger.tdebug(f"Generic child lookup for enumeration properties failed: {e}")

            # Step 4: If mapping not yet found, check properties of the DataType node
            if mapping is None:
                try:
                    props = await data_type_node.get_properties()
                    for prop in props:
                        browse_name = await prop.read_browse_name()
                        if browse_name.Name in ("EnumStrings", "EnumValues"):
                            prop_val = await prop.read_value()
                            if browse_name.Name == "EnumStrings" and isinstance(prop_val, list):
                                mapping = {i: lt.Text for i, lt in enumerate(prop_val)}
                                break
                            elif browse_name.Name == "EnumValues" and isinstance(prop_val, list):
                                mapping = {ev.Value: ev.DisplayName.Text for ev in prop_val}
                                break
                except Exception as e:
                    logger.tdebug(f"Error reading properties from DataType node: {e}")

        # Step 5: If still not found, check Variable node properties (non-standard fallback)
        if mapping is None:
            try:
                props = await node.get_properties()
                for prop in props:
                    browse_name = await prop.read_browse_name()
                    if browse_name.Name in ("EnumStrings", "EnumValues"):
                        prop_val = await prop.read_value()
                        if browse_name.Name == "EnumStrings" and isinstance(prop_val, list):
                            mapping = {i: lt.Text for i, lt in enumerate(prop_val)}
                            break
                        elif browse_name.Name == "EnumValues" and isinstance(prop_val, list):
                            mapping = {ev.Value: ev.DisplayName.Text for ev in prop_val}
                            break
            except Exception as e:
                logger.tdebug(f"Error reading properties from Variable node: {e}")
        
        # If no mapping was found, this node likely isn't an enumeration
        if mapping is None:
            logger.warning("No enumeration mapping found. This node is probably not an enumeration.")
            return None

        # Step 6: Build TEnum
        try:
            display_name_obj = await node.read_display_name()
            enum_name = display_name_obj.Text if display_name_obj else "UnknownEnum"
        except Exception as e:
            logger.tdebug(f"Error reading display name: {e}")
            enum_name = "UnknownEnum"

        # Create an enum identifier by combining the NamespaceIndex and Identifier.
        try:
            namespace = data_type_node_id.NamespaceIndex
            identifier = data_type_node_id.Identifier  # assuming this is an int
            enum_id = (namespace << 32) | identifier
        except Exception as e:
            logger.tdebug(f"Error constructing enum id: {e}")
            enum_id = None

        t_enum = TEnum(
            id=enum_id,
            name=enum_name,
            states=mapping
        )
        return t_enum

    async def process_node_as_enum(self, node):
        """
        If the node is an enum, build a TEnum and add it to the cache.
        """
        t_enum = await self.read_enum_values(node)
        logger.tdebug(f"The TEnum is: {t_enum}")
        if t_enum:
            self.add_to_cache(t_enum)
        else:
            logger.warning(f"The node {node} not contains an enumeration; therefore this node is probably not an enumeration.")  

class SubscriptionHandler:
    """
    The SubscriptionHandler is used to handle the data that is received for the subscription.
    https://github.com/FreeOpcUa/opcua-asyncio/blob/master/asyncua/client/client.py#L732
    """
    # We need to pass output_tstore to the SubscriptionHandler class so that it can be used inside the datachange_notification() function
    def __init__(self, output_tstore: OutputTStore, server_name: str, config: dict, monitored_items_map: dict):
        self.output_tstore = output_tstore
        self.server_name = server_name
        self.config = config
        self.monitored_items_map = monitored_items_map
        self.additional_valid_status_codes = config.get('workarounds', {}).get('additional_valid_status_codes', [])
        try:
            self.dataset_name = settings.DATASET_NAME
            if self.dataset_name is None:
                raise RuntimeError("DATASET_NAME is not set in the configuration.")
        except Exception as e:
            logger.warning(f"Failed to retrieve DATASET_NAME from config: {e}")
            raise RuntimeError("Failed to retrieve DATASET_NAME from config.") from e
    
    async def datachange_notification(self, node: Node, val: Any, data: Any):
        """
        Callback for asyncua Subscription.
        This method will be called when the Client received a data change message from the Server.
        """
        # Validate status code
        status_code = data.monitored_item.Value.StatusCode
        if status_code.is_bad() and status_code.value not in self.additional_valid_status_codes:
            logger.warning(f"Bad status code for node {node}: {status_code.name}")
            return
        
        # Retrieve various attributes for each node
        node_id_str = str(node)  # Full NodeId string
        namespace_index = node.nodeid.NamespaceIndex
        identifier_type = node.nodeid.NodeIdType.name
        identifier = node.nodeid.Identifier  # Identifier directly
        # Cache attributes to avoid repeated server calls
        try:
            node_class = str((await node.read_node_class()).name)
        except Exception as e:
            logger.warning(f"Failed to read node class for {node_id_str}: {e}")
            node_class = "Unknown"
        try:
            browse_name = str((await node.read_browse_name()).Name)
        except Exception as e:
            logger.warning(f"Failed to read browse name for {node_id_str}: {e}")
            browse_name = "Unknown"
        try:
            display_name = str((await node.read_display_name()).Text)
        except Exception as e:
            logger.warning(f"Failed to read display name for {node_id_str}: {e}")
            display_name = "Unknown"

        # Get monitored item
        item = self.monitored_items_map.get(node_id_str)
        if not item:
            logger.warning(f"No monitored item found for node {node_id_str}")
            return
        
        tstore_labels = item.get('tstore_labels', {})
        # Handle timestamp source
        timestamp_source = self.config.get('timestamp_source', 'source')
        if timestamp_source == 'gather':
            timestamp = datetime.datetime.now(datetime.timezone.utc)
        elif timestamp_source == 'server':
            timestamp = data.monitored_item.Value.ServerTimestamp
        else:  # source
            timestamp = data.monitored_item.Value.SourceTimestamp
            
        # Create a dictionary of tags using the retrieved attributes
        tags = {
            "NodeId": node_id_str,
            "NamespaceIndex": namespace_index,
            "IdentifierType": identifier_type,
            "Identifier": identifier,
            "NodeClass": node_class,
            "BrowseName": browse_name,
            "DisplayName": display_name
        }
        
        # Add server name if it exists
        if self.server_name:
            tags["Server"] = self.server_name

        tags.update(tstore_labels) # Add default tags to the tags dictionary

        # Handle optional fields
        # fields = {}
        # optional_fields = self.config.get('optional_fields', [])
        # if "DataType" in optional_fields:
        #     data_type = await node.read_data_type()
        #     fields["DataType"] = str(data_type)
        # if "Quality" in optional_fields:
        #     fields["Quality"] = status_code.name      

        # Join the tags into a string with key=value pairs separated by commas
        tags_str = ",".join([f"{k}={v}" for k, v in tags.items()])
         
        # If LOG_ONLY is True, just print or log the result
        if settings.OPERATION_MODE == OperationMode.LOG_ONLY.value:
            logger.info(f"[LOG_ONLY] {self.dataset_name}: value={val}, timestamp={timestamp}, labels={tags_str}")
        else:
            # Enqueue the data into OutputTStore    
            await self.output_tstore.enqueue_data(
                metric=self.dataset_name,
                value=val,
                timestamp=timestamp,
                labels=tags_str,
                pytz=None
            )

class OpcUaManager:
    """
    OpcUaManager encapsulates the OPC UA connection setup, security configuration,
    subscriptions, browsing, and other client operations.
    """
    def __init__(self, config: dict):
        self.client: Client = None
        self.config = config
        self.enum_cache = {}  # Cache for Enum Mappings
        self.subscriptions = []  # Track active subscriptions

        self.connection_timeout_sec = config.get('connection_timeout_sec', 30)

        self.state = ConnectionState.DISCONNECTED # tracking the connection state
        self.force_reconnect = False # force a reconnect to the server
        self.consecutive_errors = 0  # Added for reconnection logic
        self.reconnect_error_threshold = config.get('reconnect_error_threshold', 2)
        self.enum_manager = OpcUaEnumerationsManager()
        # Local variable counters
        self.connection_success_count = 0
        self.connection_errors_count = 0
        self.data_points_count = 0

    async def ensure_session(self):
        """
        Make sure the current secure channel & session are valid.
        Re-connect silently if necessary (does **not** increment
        consecutive_errors).
        """
        if self.force_reconnect or self.state != ConnectionState.CONNECTED:
            await self.ensure_connected()
            self.force_reconnect = False
    
    async def ensure_connected(self):
        """
        Make sure `self.client` is connected.
        Retries with simple exponential back-off when the first attempt fails.
        """
        if self.state == ConnectionState.CONNECTED and not self.force_reconnect:
            return self.client
        if self.client:
            await self.disconnect()
        if not self.client:
            self.client = await self.create_client()
        opcua_endpoint_url = self.config.get('opcua_endpoint_url')
        retries = self.config.get("connection_retries", 3)
        first_delay = self.config.get("connection_retry_delay", 2)
        self.state = ConnectionState.CONNECTING  # Set transitional state
        for attempt in range(1, retries + 1):
            try:
                logger.tdebug(f"Trying to connect to {opcua_endpoint_url} ...")
                await self.client.connect()
                self.state = ConnectionState.CONNECTED
                self.connection_success_count += 1
                logger.info(f"Client connected on attempt {attempt}/{retries}")
                return self.client
            except ua.UaStatusCodeError as ua_err:
                self.connection_errors_count += 1
                self._log_ua_error(
                    ua_err,
                    f"Connection attempt {attempt}/{retries} failed",
                    extra_details={"endpoint": opcua_endpoint_url}
                )
                if attempt < retries:
                    delay = min(first_delay * (2 ** (attempt - 1)), 30)
                    logger.info(f"Retrying connection to {opcua_endpoint_url} in {delay} seconds...")
                    await asyncio.sleep(delay)
                else:
                    self.state = ConnectionState.ERROR
                    try:
                        status_code_name, status_code_doc = get_name_and_doc(ua_err.code)
                    except (TypeError, AttributeError):
                        status_code_name, status_code_doc = "Unknown", f"Invalid status code: {ua_err.code}"
                    raise RuntimeError(
                        f"Failed to connect after {retries} retries to {opcua_endpoint_url}. "
                        f"Last error: {status_code_name} ({status_code_doc})"
                    ) from ua_err
            except ConnectionError as ce:
                self.connection_errors_count += 1
                logger.error(
                    f"Connection attempt {attempt}/{retries} failed due to network issue: {ce}. "
                    f"Check network connectivity to {opcua_endpoint_url}"
                )
                logger.debug(f"Stack trace: {traceback.format_exc()}")
                if attempt < retries:
                    delay = min(first_delay * (2 ** (attempt - 1)), 30)
                    logger.info(f"Retrying in {delay} seconds...")
                    await asyncio.sleep(delay)
                else:
                    self.state = ConnectionState.ERROR
                    raise RuntimeError(
                        f"Failed to connect after {retries} retries to {opcua_endpoint_url}. "
                        f"Network error: {ce}"
                    ) from ce
            except Exception as e:
                self.connection_errors_count += 1
                logger.error(
                    f"Connection attempt {attempt}/{retries} failed with unexpected error: {e}\n{traceback.format_exc()}. "
                    f"Type: {type(e).__name__}"
                )
                logger.debug(f"Stack trace: {traceback.format_exc()}")
                if attempt < retries:
                    delay = min(first_delay * (2 ** (attempt - 1)), 30)
                    logger.info(f"Retrying in {delay} seconds...")
                    await asyncio.sleep(delay)
                else:
                    self.state = ConnectionState.ERROR
                    raise RuntimeError(
                        f"Failed to connect after {retries} retries to {opcua_endpoint_url}. "
                        f"Unexpected error: {e}"
                    ) from e
        self.state = ConnectionState.DISCONNECTED
        raise RuntimeError(f"Unable to connect after {retries} retries")
    
    async def disconnect(self):
        """
        Disconnect the client and log detailed information about the disconnection process.
        """
        if not self.client or self.state == ConnectionState.DISCONNECTED:
            logger.debug("Client already disconnected or not initialized.")
            return
        
        try:
            logger.info(f"Disconnecting from {self.config.get('opcua_endpoint_url')}. Current state: {self.state}")
            # Delete all active subscriptions
            for subscription in self.subscriptions:
                try:
                    logger.info(f"Deleting subscription with ID {subscription.subscription_id}")
                    await subscription.delete()
                except Exception as e:
                    logger.error(f"Failed to delete subscription: {e}")
            self.subscriptions.clear()
            await self.client.disconnect()
            self.state = ConnectionState.DISCONNECTED
            logger.info("Client successfully disconnected.")
        except ua.UaStatusCodeError as ua_err:
            self._log_ua_error(ua_err, "Failed to disconnect")
        except ConnectionError as ce:
            logger.error(f"Failed to disconnect due to network issue: {ce}")
            logger.debug(f"Stack trace: {traceback.format_exc()}")
        except Exception as e:
            logger.error(f"Unexpected error during disconnection: {e}. Type: {type(e).__name__}")
            logger.debug(f"Stack trace: {traceback.format_exc()}")
        finally:
            self.client = None
            self.state = ConnectionState.DISCONNECTED
            logger.info("Client set to None and state set to Disconnected.")
    
    async def restore_session(self):
        try:
            await self.client.activate_session()
            logger.info("Session restored")
        except ua.UaStatusCodeError as e:
            logger.error(f"Failed to restore session: {e}")
            self.force_reconnect = True

    @staticmethod
    def get_security_mode(mode: str):
        return {
            "Invalid": ua.MessageSecurityMode.Invalid,  # Invalid mode
            "None": ua.MessageSecurityMode.None_,  # No security
            "Sign": ua.MessageSecurityMode.Sign,  # Signing but no encryption
            "SignAndEncrypt": ua.MessageSecurityMode.SignAndEncrypt  # Both signing and encryption
        }.get(mode, ua.MessageSecurityMode.None_)  # Fallback to None if mode not found

    @staticmethod
    def get_security_policy(policy: str):
        return {
            "None": ua.SecurityPolicyType.NoSecurity,  
            "Basic128Rsa15_Sign": ua.SecurityPolicyType.Basic128Rsa15_Sign,  
            "Basic128Rsa15_SignAndEncrypt": ua.SecurityPolicyType.Basic128Rsa15_SignAndEncrypt,  
            "Basic256_Sign": ua.SecurityPolicyType.Basic256_Sign,  
            "Basic256_SignAndEncrypt": ua.SecurityPolicyType.Basic256_SignAndEncrypt,  
            "Basic256Sha256_Sign": ua.SecurityPolicyType.Basic256Sha256_Sign, 
            "Basic256Sha256_SignAndEncrypt": ua.SecurityPolicyType.Basic256Sha256_SignAndEncrypt,  
        }.get(policy, ua.SecurityPolicyType.NoSecurity)
    
    @staticmethod
    async def is_enumeration_node(node: Node) -> bool:
        """
        Determine if an OPC UA node represents an Enumeration.
        Steps:
        1. Retrieve the DataType node from the Variable node.
        2. Check the DataTypeDefinition attribute (OPC UA 1.04+ standard).
        3. Use a direct child lookup as a shortcut (if supported).
        4. Inspect DataType node properties (EnumStrings/EnumValues, older standard).
        5. Inspect Variable node properties (non-standard fallback).
        6. Return False if no enumeration indicators are found.
        
        This method checks the DataType node (standard approach) and falls back to the Variable node
        (non-standard implementations where EnumStrings/EnumValues are attached directly).
        
        Args:
            node: An OPC UA Variable node.
            
        Returns:
            bool: True if the node is an Enumeration, False otherwise.
        """

        # Step 1: Retrieve the DataType node from the Variable node
        try:
            data_type_node_id = await node.read_data_type()  # Get NodeId of the DataType
            data_type_node = Node(node.session, data_type_node_id)
        except Exception as e:
            logging.warning(f"Failed to retrieve DataType node: {e}")
            data_type_node = None

        # Step 2: Check DataTypeDefinition attribute (OPC UA 1.04+)
        # If present, it may define EnumValues or EnumStrings directly
        if data_type_node:
            try:
                data_type_def = await data_type_node.read_data_type_definition()
                logger.tdebug(f"DataTypeDefinition: {data_type_def}")
                # Use type checking if a dedicated EnumDefinition is available
                # https://reference.opcfoundation.org/v105/Core/docs/Part5/12.2.12/#12.2.12.4
                if isinstance(data_type_def, ua.EnumDefinition):
                    return True
                # Check attributes as fallback if type check doesn't catch it
                if hasattr(data_type_def, 'EnumValues') and data_type_def.EnumValues:
                    return True
                if hasattr(data_type_def, 'EnumStrings') and data_type_def.EnumStrings:
                    return True
            except ua.UaStatusCodeError as e:
                logger.tdebug(f"DataTypeDefinition not supported or empty: {e}")

            # Step 3:Generic lookup for enumeration indicators
            try:
                # Retrieve all child nodes of the DataType node
                children = await data_type_node.get_children()
                for child in children:
                    try:
                        # Read the BrowseName of each child node
                        browse_name = await child.read_browse_name()
                        # Check if the child's name indicates an enumeration property
                        if browse_name.Name in ("EnumStrings", "EnumValues"):
                            return True
                    except Exception as inner_e:
                        logger.tdebug(f"Failed to read browse name for a child node: {inner_e}")
            except Exception as e:
                logger.tdebug(f"Generic child lookup for enumeration properties failed: {e}")    

            # Step 4: Check DataType node properties (older standard)
            # Look for EnumStrings or EnumValues as properties of the DataType
            try:
                properties = await data_type_node.get_properties()
                for prop in properties:
                    browse_name = await prop.read_browse_name()
                    logger.tdebug(f"DataType property: {browse_name}")
                    if browse_name.Name in ("EnumStrings", "EnumValues"):
                        return True
            except Exception as e:
                logger.warning(f"Error reading DataType properties: {e}")

        # Step 5: Check Variable node properties (non-standard fallback)
        # Some servers attach EnumStrings/EnumValues directly to the Variable node,
        # deviating from the spec due to legacy or custom implementations
        try:
            properties = await node.get_properties()
            for prop in properties:
                browse_name = await prop.read_browse_name()
                logger.tdebug(f"Variable property: {browse_name}")
                if browse_name.Name in ("EnumStrings", "EnumValues"):
                    return True
        except Exception as e:
            logger.warning(f"Error reading Variable properties: {e}")

        # Step 6: No enumeration indicators found
        return False

    async def create_client(self) -> Client:
        """
        Creates and returns a configured OPC UA client.
        
        Args:
            config (dict): The OPC UA configuration dictionary.

        Returns:
            Client: A configured and connected OPC UA client instance.
        """

        logger.info(f"Creating OPC UA client for {self.config.get('opcua_endpoint_url')}")

        opcua_endpoint_url = self.config.get('opcua_endpoint_url')
        user_identity = self.config.get('user_identity', {'auth_method': 'Anonymous'})
        security_mode = self.config.get('security_mode', 'None')
        security_policy = self.config.get('security_policy', 'None')

        try:
            # Create OPC UA client
            client = Client(url=opcua_endpoint_url, timeout=self.connection_timeout_sec)

            # Handle user identity
            user_token_type = user_identity.get('auth_method', 'Anonymous')
            logger.info(f"Configuring authentication: {user_token_type}")
            if user_token_type == UserIdentityType.USERNAME_PASSWORD.value:
                username = user_identity.get('username', '')
                password = user_identity.get('password', '')
                client.set_user(username)
                client.set_password(password)
                logger.info(f"Configured UserName authentication for user: {username}")
            elif user_token_type == UserIdentityType.CERTIFICATE.value:
                if not os.path.exists(settings.CLIENT_CERT_PATH) or not os.path.exists(settings.CLIENT_KEY_PATH):
                    logger.error(f"Certificate or private key file not found: {settings.CLIENT_CERT_PATH}, {settings.CLIENT_KEY_PATH}")
                    raise FileNotFoundError(
                        f"Certificate or private key file not found: {settings.CLIENT_CERT_PATH}, {settings.CLIENT_KEY_PATH}"
                    )
                logger.info(f"Using Certificate authentication with certificate: {settings.CLIENT_CERT_PATH}")

                await client.set_security(
                    policy=self.get_security_policy(security_policy),
                    mode=self.get_security_mode(security_mode),
                    certificate=settings.CLIENT_CERT_PATH,
                    private_key=settings.CLIENT_KEY_PATH
                )
                logger.info("Using Certificate for authentication")

            elif user_token_type == UserIdentityType.ANONYMOUS.value:
                # Anonymous case, no further action required
                logger.info("Configured Anonymous authentication")
            else:
                logger.error(f"Unsupported user identity type: {user_token_type}")
                raise ValueError(f"Unsupported user identity type: {user_token_type}")

             # Apply security mode and policy
            # Check if the security policy is not 'None', then certificate and private_key are required
            if security_policy != "None":
                await client.set_security(
                    policy=self.get_security_policy(security_policy),
                    mode=self.get_security_mode(security_mode),
                    certificate=settings.CLIENT_CERT_PATH,
                    private_key=settings.CLIENT_KEY_PATH
                )
                logger.info(f"Applied security policy: {security_policy}, mode: {security_mode}")
            else: 
                logger.warning("No security policy specified for Certificate authentication; connection may be insecure")
                   
            return client   
        except ConnectionError as ce:
            logger.error(f"Connection error: {ce}")
            raise RuntimeError("Failed to connect to OPC UA server: ConnectionError") from ce
        except Exception as e:
            logger.error(f"Failed to create and connect OPC UA client: {e}")
            raise RuntimeError("Failed to create OPC UA client") from e

    async def get_server_application_name(self) -> str:
        """
        Read the server's ApplicationName without touching the live session.
        Retries with exponential back-off if the attempt fails.
        
        Returns:
            str: The server's ApplicationName if available, else "Unknown Server".
        """
        logger.tdebug("Getting server application name")
        uri = self.config.get("opcua_endpoint_url", "opc.tcp://localhost:4840")
        retries = self.config.get("connection_retries", 3)
        first_delay = self.config.get("connection_retry_delay", 2)  # seconds

        for attempt in range(1, retries + 1):
            try:
                logger.tdebug(f"Attempt {attempt} of {retries} for getting server application name")
                tmp = Client(uri, timeout=self.connection_timeout_sec)
                logger.tdebug(f"Connecting to temporary client")
                edps = await tmp.connect_and_get_server_endpoints()
                await tmp.disconnect()
                if edps and edps[0].Server.ApplicationName:
                    logger.info(f"Successfully retrieved server application name on attempt {attempt}/{retries}")
                    logger.info(f"Server Application Name: {edps[0].Server.ApplicationName.Text}")
                    return edps[0].Server.ApplicationName.Text
            except Exception as e:
                logger.error(f"Error getting server application name on attempt {attempt}/{retries}: {e}\n{traceback.format_exc()}")
                if attempt < retries:
                    delay = min(first_delay * (2 ** (attempt - 1)), 30)  # Exponential back-off, capped at 30s
                    logger.info(f"Retrying in {delay} seconds...")
                    await asyncio.sleep(delay)
            finally:
                if 'tmp' in locals():
                    try:
                        await tmp.disconnect()
                        logger.tdebug("Temporary client disconnected.")
                    except Exception as e:
                        logger.error(f"Error disconnecting temporary client: {e}")

        logger.error(f"Failed to retrieve server application name after {retries} attempts.")
        return ""

    async def monitor_values(self, monitored_items: list, output_tstore: OutputTStore, server_name: str):
        """
        Monitors OPC UA node values and logs their changes.
        """
        subscription = None  # Initialize subscription to avoid referencing before assignment
        retries = self.config.get('read_retry_count', 3)
        retry_timeout = self.config.get('read_retry_timeout', 2)  # seconds
        workarounds = self.config.get('workarounds', {})
        use_unregistered_reads = workarounds.get('use_unregistered_reads', False)
        additional_valid_status_codes = workarounds.get('additional_valid_status_codes', [])

        # Monitoring parameters
        monitoring_params = self.config.get('monitoring_parameters', {})
        default_sampling_interval = monitoring_params.get('sampling_interval', 500)
        queue_size = monitoring_params.get('queue_size', 25)

        # Subscription parameters
        subscription_params = self.config.get('subscription_parameters', {})
        publishing_interval = subscription_params.get('publishing_interval', 1000)
        max_keepalive = subscription_params.get('max_keepalive_count', 3)
        lifetime_count = subscription_params.get('max_lifetime_count', 240)

        node_ids = [item['node_id'] for item in monitored_items]
        # Create a node_id to item mapping for O(1) lookup
        monitored_items_map = {item['node_id']: item for item in monitored_items}
        
        for attempt in range(retries):
            try:
                await self.ensure_session() # Ensure the client is connected
                client = self.client
                # Log monitoring start with structured data
                logger.info(
                    f"Starting node monitoring: "
                    f"node_count={len(node_ids)}, "
                    f"endpoint={self.config['opcua_endpoint_url']}, "
                    f"attempt={attempt + 1}, "
                    f"use_unregistered_reads={use_unregistered_reads}"
                )

                # Check each node before subscribing
                logger.info("Starting node validation")
                nodes = []
                valid_node_ids = []
                for node_id in node_ids:
                    try:
                        node = self.client.get_node(node_id)
                        display_name = await node.read_display_name()
                        logger.info(f"Node {node_id} is valid. Display name: {display_name.Text}")
                        nodes.append(node)
                        valid_node_ids.append(node_id)
                    except ua.UaStringParsingError as e:
                        logger.error(f"Invalid node ID {node_id}: {e}. Skipping this node.")
                        continue
                    except ua.UaStatusCodeError as ua_err:
                        self._log_ua_error(ua_err, f"Failed to validate node {node_id}")
                        logger.warning(f"Node {node_id} validation failed. Skipping this node.")
                        continue
                    except Exception as e:
                        logger.error(
                            f"Failed to validate node {node_id}: {e}. Type: {type(e).__name__}. Skipping this node."
                        )
                        logger.debug(f"Stack trace: {traceback.format_exc()}")
                        continue

                if not nodes:
                    logger.error(f"No valid nodes to monitor. Node IDs: {node_ids}")
                    return
                # Proceed to subscribe to valid nodes only
                # Create subscription parameters
                sub_params = ua.CreateSubscriptionParameters()
                sub_params.RequestedPublishingInterval = publishing_interval
                sub_params.RequestedMaxKeepAliveCount = max_keepalive
                sub_params.RequestedLifetimeCount = lifetime_count
                sub_params.MaxNotificationsPerPublish = 0
                sub_params.PublishingEnabled = True
                sub_params.Priority = 0

                subscription = await client.create_subscription(
                    sub_params,
                    SubscriptionHandler(
                        output_tstore, 
                        server_name,  
                        self.config,
                        monitored_items_map
                    )
                )
                logger.info(f"Created subscription with ID {subscription.subscription_id}")
                self.subscriptions.append(subscription)

                for node in nodes:
                    # Check if the node is an enumeration node
                    node_id = str(node)
                    item = monitored_items_map.get(node_id)
                    try:
                        # Use per-node sampling_interval if specified, else global default
                        node_sampling_interval = item.get('sampling_interval', default_sampling_interval)
                        if node_sampling_interval <= 0:
                            logger.warning(f"Invalid sampling_interval {node_sampling_interval} for node {node_id}. Using default: {default_sampling_interval}ms")
                            node_sampling_interval = default_sampling_interval

                        logger.info(f"Subscribing to node {node_id} with sampling_interval={node_sampling_interval}ms, queue_size={queue_size}")

                        
                        # If we suspect it's an enum node
                        is_enum = await self.is_enumeration_node(node)
                        if is_enum:
                            logger.tdebug(f"Node {node_id} is an enumeration node.")
                            await self.enum_manager.process_node_as_enum(node)

                        #Subscribe to data changes
                        if use_unregistered_reads: 
                            logger.info(f"Subscribing to node {node_id} using unregistered reads")
                            await subscription.subscribe_data_change(
                                node,
                                sampling_interval=node_sampling_interval,
                                queuesize=queue_size
                            )
                        else:
                            logger.info(f"Subscribing to node {node_id} using registered reads")
                            # Register node for optimized reads (if supported by server)
                            registered_node = await self.client.register_nodes([node])
                            await subscription.subscribe_data_change(
                                registered_node[0],
                                sampling_interval=node_sampling_interval,
                                queuesize=queue_size
                                )

                        await asyncio.sleep(0.1)  # Prevent overwhelming the server
                    except ua.UaStatusCodeError as ua_err:
                        self._log_ua_error(ua_err, f"Failed to subscribe to node {node_id}")
                        continue
                    except Exception as e:
                        logger.error(
                            f"Failed to subscribe to node {node_id}: {e}. Type: {type(e).__name__}"
                        )
                        logger.debug(f"Stack trace: {traceback.format_exc()}")
                        continue
                # Keep subscription alive
                while True:
                    try:
                        await asyncio.sleep(1)
                    except ConnectionError as ce:
                        self.consecutive_errors += 1
                        logger.error(
                            f"Connection lost during monitoring: {ce}. "
                            f"Consecutive errors: {self.consecutive_errors}. "
                            f"Forcing reconnect: {self.force_reconnect}"
                        )                        
                        self.force_reconnect = True
                        break
                    except asyncio.CancelledError:
                        logger.info("Subscription task was cancelled. Exiting monitoring loop.")
                        break
            except ua.UaStatusCodeError as ua_err:
                self.consecutive_errors += 1
                self._log_ua_error(
                    ua_err,
                    f"Monitoring attempt {attempt + 1}/{retries} failed",
                    extra_details={"node_count": len(node_ids), "endpoint": self.config['opcua_endpoint_url']}
                )
                if ua_err.code in (
                    ua.StatusCodes.BadSessionIDInvalid,
                    ua.StatusCodes.BadSessionNotActivated,
                    ua.StatusCodes.BadSecureChannelIDInvalid
                ):
                    logger.warning("Session or secure channel invalid, forcing reconnect")
                    self.force_reconnect = True
                if self.consecutive_errors >= self.reconnect_error_threshold:
                    logger.warning(f"Reached error threshold ({self.reconnect_error_threshold}), forcing reconnect")
                    self.force_reconnect = True
                if attempt < retries - 1:
                    await asyncio.sleep(retry_timeout)
                continue
            except Exception as e:
                self.consecutive_errors += 1
                logger.error(
                    f"Monitoring attempt {attempt + 1}/{retries} failed: {e}. "
                    f"Type: {type(e).__name__}. Consecutive errors: {self.consecutive_errors}"
                )
                logger.debug(f"Stack trace: {traceback.format_exc()}")
                if attempt < retries - 1:
                    await asyncio.sleep(retry_timeout)
                continue
            else:
                # Reset error counter on success
                self.consecutive_errors = 0
                self.force_reconnect = False
                logger.info("Monitoring started successfully")
                return  # Success
            finally:
                if subscription:
                    try:
                        logger.info(f"Deleting subscription with ID {subscription.subscription_id}")
                        await subscription.delete()
                    except Exception as e:
                        logger.error(f"Failed to delete subscription: {e}. Type: {type(e).__name__}")
                        logger.debug(f"Stack trace: {traceback.format_exc()}")
        # All retries failed
        logger.error(f"Failed to monitor nodes after {retries} attempts. Node IDs: {node_ids}, Consecutive errors: {self.consecutive_errors}")
        raise RuntimeError(f"Failed to monitor nodes after {retries} attempts")
    
    async def start_client(self, output_tstore: OutputTStore):
        """
        Starts the OPC UA client and monitors the values of configured nodes.
        
        Args:
            output_tstore (OutputTStore): Instance to handle data storage.
        """
        try:
            # Access the configuration from settings
            if not self.config:
                raise RuntimeError("OPC UA configuration is not loaded or is invalid.")
            
            # Retrieve monitored items and validate
            monitored_items = self.config.get('monitored_items', [])
            if not monitored_items:
                logger.error("No monitored items found. Skipping monitoring.")
                return
            
            # Fetch and log the server name
            server_name = await self.get_server_application_name()



            # Create and connect the OPC UA client
            await self.ensure_connected() # Ensure the client is connected

            logger.info(f"Connected to OPC UA Server: {server_name}")

            # Monitor values for the items defined in monitored_items
            await self.monitor_values(monitored_items, output_tstore, server_name)

        except asyncio.CancelledError:
            logger.error("OPC UA client task was cancelled.")
            raise
        except ConnectionError as ce:
            logger.error(f"Connection error: {ce}")
            raise RuntimeError("Failed to connect to OPC UA server: ConnectionError") from ce
        except Exception as e:
            logger.error(f"Failed to connect to OPC UA server: {e}")
            raise RuntimeError("Failed to connect to OPC UA server") from e
        finally:
            if self.client:
                try:
                    await self.client.disconnect()
                    logger.info("Client disconnected.")
                except Exception as e:
                    logger.error(f"Error during client disconnection: {e}")
    
    def get_node(self, nodeid):
        return self.client.get_node(nodeid)
    
    async def browse_node(self, node) -> Dict:
        """
        Recursively browse a node and retrieve its children.
        """
        node_info = {}
        try:
            display_name = await node.read_display_name()
            node_info['name'] = display_name.Text
            node_info['node_id'] = str(node.nodeid)

            # Retrieve children of the current node
            children = await node.get_children()

            if children:
                node_info['children'] = []
                for child in children:
                    child_info = await self.browse_node(child)
                    node_info['children'].append(child_info)
        except Exception as e:
            logger.error(f"Error browsing node {node}: {e}")
        return node_info

    async def get_available_items(self) -> List[Dict[str, str]]:
        """
        Retrieves available items (browsing nodes) from the server.
        """
        available_items = []
        
        try:
            # Ensure the client is connected
            if not self.client:
                raise ConnectionError("OPC UA client is not connected")
            
            root_node = self.client.nodes.root
            objects_node = self.client.nodes.objects

            # Browse the objects node to get available items
            children = await objects_node.get_children()

            for child in children:
                try:
                    display_name = await child.read_display_name()
                    node_id = child.nodeid
                    available_items.append({
                        "name": display_name.Text,
                        "node_id": str(node_id)
                    })
                except Exception as e:
                    logger.error(f"Failed to read child node: {child} - {e}")
                    continue  # Continue with the next node if one fails
                    
        except ConnectionError as ce:
            logger.error(f"Connection error: {ce}")
        except Exception as e:
            logger.error(f"An error occurred while browsing available items: {e}")
        
        return available_items

    async def get_item_details(self, temp_client: Client = None, monitored_items: List[MonitoredItem] = None) -> List[Dict]:
        """
        Retrieve detailed information for monitored items.

        Args:
            temp_client (Client): An optional temporary OPC UA client. If provided, it will be used.
                                  Otherwise, the instance client will be used.
            monitored_items (List[MonitoredItem]): List of monitored items.

        Returns:
            list: A list of dictionaries containing details for each monitored item.
        """
        item_details = []

        # Retrieve monitored items from settings
        monitored_items = self.config.get('monitored_items', [])
        if not monitored_items:
            logger.warning("No monitored items found in the configuration.")
            return item_details

        # Use the temporary client if provided; otherwise, fall back to the instance client
        client = temp_client if temp_client else self.client
        if not client:
            raise ConnectionError("No OPC UA client is available. Please provide a temporary client or start the instance client.")

        for item in monitored_items:
            node_id = item['node_id']
            if not node_id:
                logger.error(f"Missing 'node_id' in monitored item: {item}")
                continue

            try:
                # Retrieve the node
                node = client.get_node(node_id)

                # Retrieve various attributes for each node
                node_id_str = str(node)  # Full NodeId string
                namespace_index = node.nodeid.NamespaceIndex
                identifier_type = node.nodeid.NodeIdType.name
                identifier = node.nodeid.Identifier  # Identifier directly
                node_class = str((await node.read_node_class()).name)
                browse_name = str((await node.read_browse_name()).Name)
                display_name = str((await node.read_display_name()).Text)

                # Add retrieved attributes to the response
                item_details.append({
                    "NodeId": node_id_str,
                    "NamespaceIndex": namespace_index,
                    "IdentifierType": identifier_type,
                    "Identifier": identifier,
                    "NodeClass": node_class,
                    "BrowseName": browse_name,
                    "DisplayName": display_name
                })

            except ua.UaStatusCodeError as ua_err:
                logger.error(f"Error fetching details for NodeId: {node_id}. UA Status Code Error: {ua_err}")
                item_details.append({
                    "NodeId": node_id,
                    "Error": f"UA Status Code Error: {ua_err}"
                })
            except Exception as e:
                logger.error(f"Error fetching details for NodeId: {node_id}. Error: {e}")
                item_details.append({
                    "NodeId": node_id,
                    "Error": f"Error: {e}"
                })
        
        return item_details

    def _log_ua_error(self, ua_err: ua.UaStatusCodeError, context: str, extra_details: dict = None):
        """
        Log a UaStatusCodeError with status code name, code, description, and optional context details.
        
        Args:
            ua_err: The UaStatusCodeError instance.
            context: A string describing the error context (e.g., "Failed to connect").
            extra_details: Optional dictionary of additional context (e.g., {"node_id": "ns=2;i=1234"}).
        """
        try:
            status_code_name, status_code_doc = get_name_and_doc(ua_err.code)
        except (TypeError, AttributeError) as e:
            # Handle non-integer code or invalid ua_err
            logger.error(f"Invalid status code: {ua_err.code}, type: {type(ua_err.code)}, error: {e}")
            status_code_name = "Unknown"
            status_code_doc = f"Invalid status code: {ua_err.code}"
        
        # Check if ua_err has a custom message different from status_code_doc
        ua_err_message = str(ua_err)
        if ua_err_message != status_code_doc:
            extra_details = extra_details.copy() if extra_details else {}
            extra_details["server_message"] = ua_err_message

        error_msg = f"{context}: UA Status Code: {status_code_name} ({ua_err.code:#010x}). Reason: {status_code_doc}"
        if extra_details:
            details_str = ", ".join(f"{k}={v}" for k, v in extra_details.items())
            error_msg += f" ({details_str})"
        
        logger.error(error_msg)
        logger.debug(f"Stack trace: {traceback.format_exc()}")