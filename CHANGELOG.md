# 1.0.0 (2025-10-21)


### Bug Fixes

* **docker:** change name from dockerfile to Dockerfile ([872b9e0](https://github.com/MichaelSaucier/extractor-opcua/commit/872b9e0eaf5eafe521c71093e56ec83611f71c1f))
* **docker:** update module label in Dockerfile from 'Interface' to 'extractor' ([b645546](https://github.com/MichaelSaucier/extractor-opcua/commit/b645546cefd88e5617e5c2088dffa00e1c68186a))
* **helm:** mounted volume for opcua_config.yaml ([b1c3873](https://github.com/MichaelSaucier/extractor-opcua/commit/b1c387313fa8aad9e63d4235c772cc1d4bfd1db2))
* **opcua_client.py:** typo in get_item_details function ([c7469b6](https://github.com/MichaelSaucier/extractor-opcua/commit/c7469b6358062ce9baea2c35d1489a9392d68a23))
* **opcua:** enhance error handling and update connection timeout ([92fa838](https://github.com/MichaelSaucier/extractor-opcua/commit/92fa838f783d278c9d6a4a0d90024d6873b3bc9c))
* **opcua:** improve error logging and connection timeout in OpcUaManager ([b4e5fe7](https://github.com/MichaelSaucier/extractor-opcua/commit/b4e5fe7461336cffe1dd434afac544c7d24d70f4))
* **opcua:** improve logging for monitored items retrieval in OpcUaManager ([dd82304](https://github.com/MichaelSaucier/extractor-opcua/commit/dd823041a91277b97e33dd805e6aa73cbd1717a3))
* **opcua:** replace logger.error with logger.terror for error logging and update publishing interval in configuration ([fbec715](https://github.com/MichaelSaucier/extractor-opcua/commit/fbec715f2c08c932001cee62114b5b201d67d70d))
* **opcua:** update read_retry_timeout type and enhance error handling in settings update ([bdccd76](https://github.com/MichaelSaucier/extractor-opcua/commit/bdccd7639a89632512fec2e876c6fe5d862db5e4))
* **release.yaml:** resolve merge conflict in semantic-release command ([6317c5b](https://github.com/MichaelSaucier/extractor-opcua/commit/6317c5ba11e7edbb03727311ee89aebbfecbc07c))
* **schemas:** update AES256 security policy enum value ([5547d2a](https://github.com/MichaelSaucier/extractor-opcua/commit/5547d2a469d116998df923ff3ff507f7c027896e))
* **tests:** enhance connection test by adding connect and disconnect steps ([5935bf5](https://github.com/MichaelSaucier/extractor-opcua/commit/5935bf5ed48cf7f2f5a784b0a56c5b057c6a37cb))


### Features

* add endpoint to get available items of opcua ([25c89c1](https://github.com/MichaelSaucier/extractor-opcua/commit/25c89c14e1afba453b96ab0401514475cdef0a48))
* add enpoint to test the selected monitored items and retrieve information ([e7bac9d](https://github.com/MichaelSaucier/extractor-opcua/commit/e7bac9dd7574ce097d6e7486199e2d14fdd7677e))
* add opcua_config.yaml configuration and refactor code structure ([e9a0ef9](https://github.com/MichaelSaucier/extractor-opcua/commit/e9a0ef9771c385d87bacac9721bc5e3b0eb83f88))
* **api:** add dynamic item validation with monitored items in `/validate-items` ([1798ccb](https://github.com/MichaelSaucier/extractor-opcua/commit/1798ccb1b524aa14fe724612f6f924aab320f79f))
* **app:** introduce health check endpoints and manage OpcUaManager state ([176f8e6](https://github.com/MichaelSaucier/extractor-opcua/commit/176f8e6e30fb07b9cc3a17401724e91399dabf69))
* **config:** remove hardcoded values and implement dynamic configuration loading ([6748320](https://github.com/MichaelSaucier/extractor-opcua/commit/67483204896c30a0ebd154168acb43eba4de9dbe))
* **helm:** add Helm chart for Kubernetes deployment ([199888c](https://github.com/MichaelSaucier/extractor-opcua/commit/199888cc99aa568f95d071d87db1c518a25fc6ca))
* **main:** enhance resource management and mode detection in application lifecycle ([0e58917](https://github.com/MichaelSaucier/extractor-opcua/commit/0e589175ac9dd02d609a1007949002f70cd934c7))
* **models:** add TEnum model for OPC UA enumeration representation ([bac4c4c](https://github.com/MichaelSaucier/extractor-opcua/commit/bac4c4c3f0394ff7bbcac1e7ad34dbb4a54a5567))
* **models:** enhance OPC UA configuration with new security and monitoring classes ([d95aebc](https://github.com/MichaelSaucier/extractor-opcua/commit/d95aebc4797bd8b92e3838dfee37fa9d5d5dbfda))
* **opcua_client.py:** refactor OPC UA client logic into a dedicated module for better code organization ([49377f6](https://github.com/MichaelSaucier/extractor-opcua/commit/49377f69e096a8fe11bd6ed11af9e2bc77258a0e))
* **opcua_client:** add output_tstore integration for data change subscriptions ([06cf417](https://github.com/MichaelSaucier/extractor-opcua/commit/06cf4173c26a131a28e2ba1a8bd7fb241bb0cfdc))
* **opcua:** add dataset name handling and improve connection error logging ([bda7d4a](https://github.com/MichaelSaucier/extractor-opcua/commit/bda7d4a2194be29d2f8f39facd791932dd725ed7))
* **opcua:** add label value escaping in SubscriptionHandler ([7d1eaa2](https://github.com/MichaelSaucier/extractor-opcua/commit/7d1eaa2c3aa493d40959deb313f895b89b171288))
* **opcua:** add string sanitization for label values ([b214e1f](https://github.com/MichaelSaucier/extractor-opcua/commit/b214e1fc5e76fcd313a411cf049598f9bd9b4494))
* **opcua:** add TestConnectionRequest schema and update connection test endpoint ([c30806c](https://github.com/MichaelSaucier/extractor-opcua/commit/c30806cc6e5b21d23c95ba21ac95248a2d87a799))
* **opcua:** add timestamp handling and enhance subscription management in OPC UA client ([63d929e](https://github.com/MichaelSaucier/extractor-opcua/commit/63d929e6ace2bd9ff06784f4019c561e01147c8d))
* **opcua:** enhance application lifecycle management and dynamic settings update ([76170ca](https://github.com/MichaelSaucier/extractor-opcua/commit/76170ca81aacd51bad09286951d20a9acd464a00))
* **opcua:** enhance certificate authentication handling and update configuration paths ([f77b62f](https://github.com/MichaelSaucier/extractor-opcua/commit/f77b62fd3570a0301cbf712060a3a3228a904272))
* **opcua:** enhance node monitoring with enumeration detection and error handling ([44f5090](https://github.com/MichaelSaucier/extractor-opcua/commit/44f5090ac89086cfea9b52fa69cb9011d426556c))
* **opcua:** enhance operation modes and logging for improved monitoring ([2ba3b70](https://github.com/MichaelSaucier/extractor-opcua/commit/2ba3b703454ca23203dd9baaef07d305a9142828))
* **opcua:** enhance session validation and error handling in OpcUaManager ([168cb76](https://github.com/MichaelSaucier/extractor-opcua/commit/168cb76dfbd60efdbceadfbcf1b88c95ec6d0602))
* **opcua:** enhance subscription handling and error management in OpcUaManager ([df58c3f](https://github.com/MichaelSaucier/extractor-opcua/commit/df58c3fd270cff133f0acd60ec1efc4fedd7b1ef))
* **opcua:** implement session management and enhance connection handling in OpcUaManager ([b699c7a](https://github.com/MichaelSaucier/extractor-opcua/commit/b699c7a9473919b8f869294c8aba7287181d45b6))
* **opcua:** improve enumeration mapping detection with additional node property checks ([5b686a3](https://github.com/MichaelSaucier/extractor-opcua/commit/5b686a3a64ab4fe66b4c8d0f185f5e141ca46ac1))
* **opcua:** improve logging and configuration for OPC UA client ([00c14d7](https://github.com/MichaelSaucier/extractor-opcua/commit/00c14d7a1892fb3d1abb1b4daf6103ac75289488))
* **opcua:** introduce connection state management and enhance error logging ([d66f8fb](https://github.com/MichaelSaucier/extractor-opcua/commit/d66f8fb26d07fc6c333bb8ca5ccba7a4b07143f1))
* **opcua:** update connection retry settings and enhance error handling ([cd70da6](https://github.com/MichaelSaucier/extractor-opcua/commit/cd70da65043882f1204caa5e67f1b7825d746cd3))
* read monitored items from opcua.conf ([831276a](https://github.com/MichaelSaucier/extractor-opcua/commit/831276a75319d686a80ca0df36ca69f952f2fce6))
* **security:** implement security policy support and improve error handling mechanisms ([72183a4](https://github.com/MichaelSaucier/extractor-opcua/commit/72183a4993d5b88f1f0fc5a42b254894995a7eb8))
* **tests:** enhance OPC UA connection validation and error handling ([ff08496](https://github.com/MichaelSaucier/extractor-opcua/commit/ff084968862be854ad4bcb58e344735535e1453a))

## [0.178.1](https://github.com/transpara/extractor-opcua/compare/0.178.0...0.178.1) (2025-07-03)


### Bug Fixes

* **release.yaml:** resolve merge conflict in semantic-release command ([6317c5b](https://github.com/transpara/extractor-opcua/commit/6317c5ba11e7edbb03727311ee89aebbfecbc07c))
