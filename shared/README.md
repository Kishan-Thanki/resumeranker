# Shared — Proto Contracts

This directory holds the gRPC/Protobuf contracts that define the communication interface between services.

## Contents

```
shared/
└── proto/
    └── analysis.proto    # AnalysisEngine service definition
```

## Rules

- **Contracts only.** No business logic lives here.
- **Versioning.** Breaking changes require a new package version (e.g. `analysis.v2`), not an in-place edit.
- **Both services must compile against this.** Changes here trigger CI for both `analysis_engine` and `analysis_dashboard`.
- **Generated code** (Python stubs from `grpc_tools.protoc`) is generated at build time inside each service, not committed here.

## Versioning Policy

See [VERSIONING.md](./VERSIONING.md).
