# Cross-compilation record

The existing qnx-build Linux x86-64 container ran the installed QNX 8 SDK. qcc advertised the GCC 12.2.0 gcc_ntox86_64 variant. Seven original project executables compiled using C11, optimization level 2 and warnings-as-errors. The receipts contain the SHA-256 values of the local build products and source inputs. Executables and SDK files stay in the owner's local build directory.

Run `python3 scripts/qnx.py build` in the configured environment to write a new receipt. A compiler receipt demonstrates a successful build. Target execution requires a separate experiment bundle. Builds in different paths or toolchains may differ byte-for-byte.
