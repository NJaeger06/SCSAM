# Third-party notices

## Star Citizen SDK

SCEWS v0.13.1 uses telemetry definitions from [Cloud Imperium Games' Star Citizen SDK sc-5.0.4](https://github.com/cig-oss/starcitizen-sdk/releases/tag/sc-5.0.4) for Alpha 5.0.0. Copyright Cloud Imperium Games.

The [SDK directory](SDK/) contains the original [licence](SDK/LICENSE), [notice](SDK/NOTICE), [version information](SDK/SDK_VERSION.md), [schema notes](SDK/SCHEMAS.md) and unmodified protobuf definitions. SCEWS compiles those definitions into `SDK/telemetry.desc` and implements its own read-only Python client. The SDK viewer and game artwork are excluded.

The Star Citizen Developer Terms and Licence apply to the SDK materials. Keep the licence and notices with copies. SCEWS is an unofficial, free, non-commercial project. Neither RSI nor Cloud Imperium Games endorses or supports it.

## SC Telemetry Deck

Earlier builds used schema resources from [Sokren's SC Telemetry Deck](https://github.com/Sokren/sc-telemetry-deck). Thank you to Sokren for the telemetry research and permission to reuse `schema/sc_extrait.desc` and `schema/sc_extrait.proto`. The upstream project also provided `tools/sc_extract_proto.py`.

The upstream files are subject to [MPL-2.0](LICENSES/MPL-2.0.txt). The underlying game schema belongs to Cloud Imperium Games. Keep applicable upstream notices with those files. The current SDK integration does not require the extracted schema.

## Audio and software dependencies

Bundled recordings, tones and user-supplied audio have separate terms. The MIT licence for original source code does not grant rights to audio assets. Only contribute or share recordings you have permission to distribute.

SCEWS uses pygame-ce, grpcio, protobuf, keyboard, pystray and Pillow. PyInstaller is used for Windows packaging. Each dependency retains its own licence.

## Original SCEWS code

Independently developed SCEWS source code is covered by the [MIT licence](LICENSE). Star Citizen and related intellectual property belong to their respective owners.

