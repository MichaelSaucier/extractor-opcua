# documentation in /transpara/docs

```mermaid
graph TD
    A[Start Application] --> B{Validate Operation Mode}
    B -->|Valid: ACTIVE or LOG_ONLY| C[Initialize Resources]
    B -->|Valid: CONFIG| D[Log Config Mode and Exit]
    B -->|Invalid| E[Log Error and Exit]
    
    C --> F[Create OpcUaManager]
    F --> G[Create OutputTStore]
    F --> H[Start OPC UA Client Task]
    G --> I[Start TStore Send Data Loop]
    
    H --> J{Connect to OPC UA Server}
    J -->|Success| K[State: Connected<br>connection_success_count++]
    J -->|Failure| L{Retry Connection<br>connection_errors_count++}
    L -->|Max Retries Exceeded| M[Log Error and Exit]
    L -->|Retry| J
    
    K --> N[Monitor Nodes]
    N --> O{Subscribe to Nodes}
    O -->|Success| P[State: Monitoring<br>consecutive_errors = 0]
    O -->|Failure| Q{Retry Subscription<br>consecutive_errors++}
    Q -->|force_reconnect=True or<br>consecutive_errors >= threshold| J
    Q -->|Retry| O
    
    P --> R[Receive Data Changes]
    R -->|LOG_ONLY| S[Log Data]
    R -->|ACTIVE| T[Enqueue Data to TStore]
    T --> I
    
    R -->|Connection Lost| U[force_reconnect=True<br>consecutive_errors++]
    U --> J

```

1. **Start Application**:
   - The app starts by running `main.py`, which initializes logging and validates the operation mode (`OPERATION_MODE`) from `settings`.

2. **Validate Operation Mode**:
   - Checks if the operation mode is valid (`ACTIVE`, `LOG_ONLY`, or `CONFIG`).
   - If invalid, logs an error and exits.
   - If `CONFIG`, logs configuration details and exits.
   - If `ACTIVE` or `LOG_ONLY`, proceeds to initialize resources.

3. **Initialize Resources**:
   - Creates an `OutputTStore` instance for data storage.
   - Creates an `OpcUaManager` instance with the OPC UA configuration from `opcua_config.yaml`.
   - Starts two background tasks:
     - OPC UA client task (`opcua_manager.start_client`) to connect and monitor nodes.
     - TStore send data loop (`output_tstore.send_data_loop`) to process enqueued data.

4. **Connect to OPC UA Server**:
   - Attempts to connect to the OPC UA server (endpoint from `opcua_config.yaml`).
   - Tracks connection state with `state` flag (`Disconnected` → `Connected`).
   - Increments `connection_success_count` on success or `connection_errors_count` on failure.
   - If connection fails, retries up to `connection_retries` times with exponential backoff.
   - If all retries fail, logs an error and exits.

5. **Monitor Nodes**:
   - Retrieves monitored items from `opcua_config.yaml` (e.g., node IDs like `ns=1;i=1450`).
   - Validates each node by reading its display name.
   - Creates a subscription with specified parameters (`publishing_interval`, `queue_size`, etc.).
   - Subscribes to each valid node, checking if it’s an enumeration node (using `OpcUaEnumerationsManager`).
   - Tracks subscription state with `consecutive_errors` counter and `force_reconnect` flag.

6. **Handle Data Changes**:
   - Receives data change notifications via `SubscriptionHandler`.
   - If `LOG_ONLY` mode, logs the data (value, timestamp, tags).
   - If `ACTIVE` mode, enqueues data to `OutputTStore` for storage.
   - Processes timestamps based on `timestamp_source` (gather, server, or source).

7. **Handle Connection Issues**:
   - If a connection error occurs (e.g., `ConnectionError` or bad status code), increments `consecutive_errors`.
   - If `consecutive_errors` reaches `reconnect_error_threshold` or specific OPC UA errors occur (e.g., `BadSessionIDInvalid`), sets `force_reconnect=True`.
   - Triggers reconnection by returning to the connection step.

8. **Shutdown**:
   - On interruption (e.g., KeyboardInterrupt) or error, cancels background tasks (`opcua_task`, `tstore_task`).
   - Disconnects the OPC UA client and logs shutdown completion.

---

### Explanation of State Machine Elements

- **Boolean Flags**:
  - `force_reconnect`: Set to `True` when a session is invalid or `consecutive_errors` exceeds the threshold, triggering a reconnection attempt.
  - `state`: Tracks connection status (`Disconnected` or `Connected`), updated during connection attempts and disconnections.

- **Counters**:
  - `connection_success_count`: Increments on successful connections.
  - `connection_errors_count`: Increments on failed connection attempts.
  - `consecutive_errors`: Tracks sequential subscription failures, reset to 0 on success, and triggers reconnection if it reaches `reconnect_error_threshold`.
  - `data_points_count`: Tracks the number of data points processed (not fully utilized in the provided code but present for monitoring).

- **Retries**:
  - Connection retries (`connection_retries`): Attempts to connect to the OPC UA server with exponential backoff.
  - Subscription retries (`read_retry_count`): Attempts to subscribe to nodes, with a delay (`read_retry_timeout`) between tries.