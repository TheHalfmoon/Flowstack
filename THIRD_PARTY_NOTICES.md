# Sources and notices

Flowstack uses independent implementations of marketing workflows. Names of other products are used for factual research. No affiliation or endorsement is implied. Do not reuse third-party service content or credentials. Neither the research nor the repository grants service access.

## OpenCreative

[OpenCreative](https://github.com/akibhabad/opencreative/tree/651aa480c751cf9e58d8ada0b46e4fae1a3a450e), copyright 2026 Volume Marketing LLC. The 15 source files under third_party/opencreative retain the [MIT license](third_party/opencreative/LICENSE), upstream attribution and [original hashes](docs/flowstack/deep-rea/opencreative-files.csv). The same license and copyright apply to adapted creative material. The bundled plugin and evaluation scripts are research inputs. CI does not install the plugin or run a provider-backed evaluation.

## Runtime

The Windows engineering archive includes unmodified CPython runtime components and accompanying license text from python.org. Its source URL and archive digest are pinned in packaging/windows.py. Linux and macOS require a compatible operator-provided Python and system libraries. The platform browser, WebKit and external decoders remain system dependencies. The build uses the toolchain versions recorded in CI. No approval to redistribute signed packages is implied.

## Datasets and optional machinery

No raw chart, customer corpus, licensed video or speech recordings are published here. Google FLEURS by Conneau et al. is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Evaluation used the referenced English and Arabic clips, local decoding and explicitly synthetic joins for mixed speech. See the media evaluation guide for versions, attribution and transformations. The US chart measurements derive from Mitchell J’s [YouTube Trending Video Dataset, version 115](https://www.kaggle.com/datasets/datasnaek/youtube-new/versions/115) under CC0. The accompanying case IDs are opaque. They label a historical proxy, not independently adjudicated spikes. Optional dependencies and any proprietary service have their own terms.

No new license is granted here for otherwise unlicensed project material.
