# Changelog

## [0.11.0](https://github.com/NetDocLab/netdoc-collector/compare/v0.10.2...v0.11.0) (2027-01-02)


### Features

* update SDK ([679c5e1](https://github.com/NetDocLab/netdoc-collector/commit/679c5e1b991555be4b7c98f0ece20fe95621a3e0))
* update SDK ([dfecc53](https://github.com/NetDocLab/netdoc-collector/commit/dfecc53f829fbfd97d9779c4c572131135154638))

## [0.10.2](https://github.com/NetDocLab/netdoc-collector/compare/v0.10.1...v0.10.2) (2027-01-01)


### Bug Fixes

* validate inventory hosts before connecting ([32f9a55](https://github.com/NetDocLab/netdoc-collector/commit/32f9a55618bf0377482bd402ce781953d53a102e))
* validate inventory hosts before connecting ([c92855a](https://github.com/NetDocLab/netdoc-collector/commit/c92855a426f60b54f83f6fb7156510b299561fa2))

## [0.10.1](https://github.com/NetDocLab/netdoc-collector/compare/v0.10.0...v0.10.1) (2026-12-29)


### Bug Fixes

* log HTTP requests only in debug mode ([841e437](https://github.com/NetDocLab/netdoc-collector/commit/841e437d5f485a4c4b1267b5983b7cb5158980e7))
* log HTTP requests only in debug mode ([0a07df6](https://github.com/NetDocLab/netdoc-collector/commit/0a07df68b9877a5c3d9200ecf84d30d987388777))

## [0.10.0](https://github.com/NetDocLab/netdoc-collector/compare/v0.9.11...v0.10.0) (2026-12-29)


### Features

* update SDK ([7a734aa](https://github.com/NetDocLab/netdoc-collector/commit/7a734aa36c726dd8e0d255e7b55af48980bcf371))
* update SDK ([23b0eb2](https://github.com/NetDocLab/netdoc-collector/commit/23b0eb297e42b641dd05d39b5f2d2258900b09c5))

## [0.9.11](https://github.com/NetDocLab/netdoc-collector/compare/v0.9.10...v0.9.11) (2026-12-29)


### Bug Fixes

* **errors:** log API errors with their refused fields ([9112deb](https://github.com/NetDocLab/netdoc-collector/commit/9112deb1c0190442f319e79c5d5cc847ea0f0165))
* **errors:** log API errors with their refused fields ([9974b78](https://github.com/NetDocLab/netdoc-collector/commit/9974b781093f49982c6a4ef686ea7967bb686606))


### Documentation

* align the MkDocs configuration ([b796677](https://github.com/NetDocLab/netdoc-collector/commit/b79667727a60898498b7ec637687c120fd6ea329))
* align the MkDocs configuration with the other components ([d583f7b](https://github.com/NetDocLab/netdoc-collector/commit/d583f7b9b6cf3032fd972f98a5b72fe292eb62ca))
* fail the build on broken links and anchors ([496c8cb](https://github.com/NetDocLab/netdoc-collector/commit/496c8cb04384a3943e6c520d44832ba0e04ee003))

## [0.9.10](https://github.com/NetDocLab/netdoc-collector/compare/v0.9.9...v0.9.10) (2026-12-28)


### Bug Fixes

* collection status, job closing and test suite, from code review ([#85](https://github.com/NetDocLab/netdoc-collector/issues/85)) ([901d54d](https://github.com/NetDocLab/netdoc-collector/commit/901d54d6860c4f47700a7d4c8c1b88bbfa3ae4c2))

## [0.9.9](https://github.com/NetDocLab/netdoc-collector/compare/v0.9.8...v0.9.9) (2026-12-27)


### Bug Fixes

* job handling, VRF collection and shutdown, from code review ([#83](https://github.com/NetDocLab/netdoc-collector/issues/83)) ([d61ffe6](https://github.com/NetDocLab/netdoc-collector/commit/d61ffe68dd74c93927c6defa60d267497a943221))

## [0.9.8](https://github.com/NetDocLab/netdoc-collector/compare/v0.9.7...v0.9.8) (2026-12-26)


### Bug Fixes

* code review di netdoc-collector ([1b16218](https://github.com/NetDocLab/netdoc-collector/commit/1b16218f8cfbc5a2e1a72b4fc050d692a6622d49))
* **dispatcher:** register the backend identifiers for Cisco XR and Aruba AOS-CX ([85b122f](https://github.com/NetDocLab/netdoc-collector/commit/85b122ff24f518484e5724878749b37cfbfac3b1))
* **inventory:** use the Netmiko driver name for Aruba AOS-CX ([ffacf40](https://github.com/NetDocLab/netdoc-collector/commit/ffacf409ff0d35781d5a6a244dc91e000875673c))
* **main:** close cancelled jobs with the status accepted by the backend ([c562f5e](https://github.com/NetDocLab/netdoc-collector/commit/c562f5e889802147bb118ce6a42efcbb6ab3deda))
* **main:** close the claimed job when the run cannot start ([d8a0291](https://github.com/NetDocLab/netdoc-collector/commit/d8a0291d6dfabe80dd8270509432aaafd42245d7))
* **main:** handle every SDK error, including an unreachable backend ([b93260c](https://github.com/NetDocLab/netdoc-collector/commit/b93260c174accfe3bf9bde5beca5152f133de4c8))
* **plugins:** send a valid manufacturing info command on HP Comware ([ae201f5](https://github.com/NetDocLab/netdoc-collector/commit/ae201f58ef3d00cabc39ff114c8523e61b283cf2))
* **scanner:** pass the enable secret of the credential to the inventory ([76f65e6](https://github.com/NetDocLab/netdoc-collector/commit/76f65e61ac5363194a0c45f29efac30fccda4f58))
* **scanner:** recognize Huawei devices returned by autodetection ([c053db6](https://github.com/NetDocLab/netdoc-collector/commit/c053db6cd953e3e9ac9502dc9b19b52459cfc41b))
* **scanner:** stop scanning when the job is cancelled or interrupted ([41c5485](https://github.com/NetDocLab/netdoc-collector/commit/41c5485266b3f68fa0f26d22463e2edaeaf36969))
* **security:** do not log the inventory when it is invalid ([0b3e319](https://github.com/NetDocLab/netdoc-collector/commit/0b3e31969f651bacc9a1d8267778cbb3bac7c3b5))
* **security:** do not quote file contents in YAML errors ([1d48198](https://github.com/NetDocLab/netdoc-collector/commit/1d481983ea957931dbedac449ab3073bc9ec594b))
* **security:** keep device output out of debug logs ([c5d1ee0](https://github.com/NetDocLab/netdoc-collector/commit/c5d1ee0a2d13ef74bf146dfce8a8a1206f80f688))
* **security:** keep files named after hosts inside the report directory ([03365fd](https://github.com/NetDocLab/netdoc-collector/commit/03365fd02e1f2b3c72fc2fb14e0b0f2a3a498b80))
* **security:** make logs, reports and inventory readable by their owner only ([1c1eccf](https://github.com/NetDocLab/netdoc-collector/commit/1c1eccf26cc0de1c1b91ada4dd2a516adbe0acbc))
* **tasks:** close each device connection as soon as the host is done ([bb3d180](https://github.com/NetDocLab/netdoc-collector/commit/bb3d180427068d3e60c634e01d2d93bba2f5aeb5))
* **tasks:** create the report directory before writing metadata ([ea50168](https://github.com/NetDocLab/netdoc-collector/commit/ea50168cf210580e044de719c7f5896db1c09fa5))
* **tasks:** detect that the backend is cancelling the job ([67ba6f5](https://github.com/NetDocLab/netdoc-collector/commit/67ba6f541f32669913020390ff0c4d60fa23621b))


### Documentation

* align README and usage with the command line and file formats ([72c7b35](https://github.com/NetDocLab/netdoc-collector/commit/72c7b35f727c9e7d854f17120a8dccc0b5fda7c0))
* **contributing:** align with the real structure, commands and CI ([b9595e5](https://github.com/NetDocLab/netdoc-collector/commit/b9595e50e66fa81a85ab52bd281c03be2130404c))
* fix the strict MkDocs build ([7cf7f35](https://github.com/NetDocLab/netdoc-collector/commit/7cf7f35de3434768dfc3f521340b61784a000ecc))
* include README and CONTRIBUTING instead of keeping diverging copies ([0301d90](https://github.com/NetDocLab/netdoc-collector/commit/0301d906a32567a3b044f98151c663ac250cee06))
* warn to run the collector from a trusted directory ([d684144](https://github.com/NetDocLab/netdoc-collector/commit/d68414417367a3b4afc771171cec5b2a372ad46c))

## [0.9.7](https://github.com/NetDocLab/netdoc-collector/compare/v0.9.6...v0.9.7) (2026-12-22)


### Bug Fixes

* update dependencies ([bf1d01e](https://github.com/NetDocLab/netdoc-collector/commit/bf1d01eca50ef656c89d8feac79166b6989e241f))

## [0.9.6](https://github.com/NetDocLab/netdoc-collector/compare/v0.9.5...v0.9.6) (2026-12-22)


### Bug Fixes

* update dependencies ([bbf636a](https://github.com/NetDocLab/netdoc-collector/commit/bbf636a7904ba12173412b9d2ebda3e838410e8f))

## [0.9.5](https://github.com/NetDocLab/netdoc-collector/compare/v0.9.4...v0.9.5) (2026-12-22)


### Bug Fixes

* update dependencies ([da93053](https://github.com/NetDocLab/netdoc-collector/commit/da930538b054cd407bbeafc840bfc3dc828c61ee))
* update dependencies ([8d6d748](https://github.com/NetDocLab/netdoc-collector/commit/8d6d7485b617f54f20a1e76cb102b4e56a6a18af))

## [0.9.4](https://github.com/NetDocLab/netdoc-collector/compare/v0.9.3...v0.9.4) (2026-12-19)


### Bug Fixes

* fix test ([34e41cb](https://github.com/NetDocLab/netdoc-collector/commit/34e41cb91afd6f9d6ac6c3e10f06c8b5a3ae2168))
* update SDK ([1f4c7bd](https://github.com/NetDocLab/netdoc-collector/commit/1f4c7bdb887611e6926c0bd15cb09dfcb58f2624))
* update SDK ([d49c9ef](https://github.com/NetDocLab/netdoc-collector/commit/d49c9ef77edff91800148b6e0f19569e67ea4436))
* update test ([84407cb](https://github.com/NetDocLab/netdoc-collector/commit/84407cb79f0633877f3829149fdda390cf809441))

## [0.9.3](https://github.com/NetDocLab/netdoc-collector/compare/v0.9.2...v0.9.3) (2026-12-14)


### Bug Fixes

* describe netmiko connect exceptions ([67d25c0](https://github.com/NetDocLab/netdoc-collector/commit/67d25c00e59b734ab89846211f6d7d791f2770ba))
* describe netmiko connect exceptions ([852ca88](https://github.com/NetDocLab/netdoc-collector/commit/852ca88fe148fdd5133264f2b166d073fcbdf0d7))

## [0.9.2](https://github.com/NetDocLab/netdoc-collector/compare/v0.9.1...v0.9.2) (2026-12-12)


### Bug Fixes

* fix duplicated logs ([72450a6](https://github.com/NetDocLab/netdoc-collector/commit/72450a6fb31003305223a5dfec502508cafd30b7))

## [0.9.1](https://github.com/NetDocLab/netdoc-collector/compare/v0.9.0...v0.9.1) (2026-12-11)


### Bug Fixes

* update sdk ([e0b9936](https://github.com/NetDocLab/netdoc-collector/commit/e0b9936943f51f81bad1ca12bd94aaaede470e66))
* update sdk ([bb00c07](https://github.com/NetDocLab/netdoc-collector/commit/bb00c070631709f9c760ed6593289fd96cfed54b))

## [0.9.0](https://github.com/NetDocLab/netdoc-collector/compare/v0.8.3...v0.9.0) (2026-12-09)


### Features

* implemented command retry in case of AAA servers timeout on Cisco IOS and NX-OS ([2216cf7](https://github.com/NetDocLab/netdoc-collector/commit/2216cf7a61583e0e640d7d6762a3fe0ee221ea48))
* introduced 200ms delay between commands ([2216cf7](https://github.com/NetDocLab/netdoc-collector/commit/2216cf7a61583e0e640d7d6762a3fe0ee221ea48))


### Bug Fixes

* increased general timeouts ([2216cf7](https://github.com/NetDocLab/netdoc-collector/commit/2216cf7a61583e0e640d7d6762a3fe0ee221ea48))
* linting ([6f6a546](https://github.com/NetDocLab/netdoc-collector/commit/6f6a546e3e9147d82e1e00d75f6aa5324f395199))
* update dependabot config ([cdcd69d](https://github.com/NetDocLab/netdoc-collector/commit/cdcd69d984be1c5d4b1acc9de6d75b8c010740bd))
* update dependabot config ([e991d59](https://github.com/NetDocLab/netdoc-collector/commit/e991d59d6b966fecde700f3f4d9c35355d75f10d))
* update dependencies ([16a39a7](https://github.com/NetDocLab/netdoc-collector/commit/16a39a7eb7520f15e1442f76b426ad2ab8d45f63))

## [0.8.3](https://github.com/NetDocLab/netdoc-collector/compare/v0.8.2...v0.8.3) (2026-10-11)


### Bug Fixes

* update SDK ([bfbed05](https://github.com/NetDocLab/netdoc-collector/commit/bfbed0505c68af680437250c81695958e6cb0760))
* update SDK ([9acc628](https://github.com/NetDocLab/netdoc-collector/commit/9acc628373c7b33beebe3b18eefbaeec500c0623))

## [0.8.2](https://github.com/NetDocLab/netdoc-collector/compare/v0.8.1...v0.8.2) (2026-09-27)


### Bug Fixes

* dump a single report file locally ([0e69888](https://github.com/NetDocLab/netdoc-collector/commit/0e698882c5b70ab3c03907126675ed2884f985cb))
* dump a single report file locally ([46e3562](https://github.com/NetDocLab/netdoc-collector/commit/46e35627765e9d28cf00d9279665447a24942640))
* fix report_path = None ([0dd754d](https://github.com/NetDocLab/netdoc-collector/commit/0dd754d44e04160173172fa552b72e8ce6955eba))

## [0.8.1](https://github.com/NetDocLab/netdoc-collector/compare/v0.8.0...v0.8.1) (2026-09-14)


### Bug Fixes

* fix WLC (IOS) collector ([98f96cc](https://github.com/NetDocLab/netdoc-collector/commit/98f96cc4187e201a58bd040a69aae36c868d7d8f))
* fix WLC (IOS) collector ([2a26d55](https://github.com/NetDocLab/netdoc-collector/commit/2a26d55fe99a4238d403105b3688c27839149f65))

## [0.8.0](https://github.com/NetDocLab/netdoc-collector/compare/v0.7.2...v0.8.0) (2026-09-14)


### Features

* added commands to NX-OS plugin ([8e0d682](https://github.com/NetDocLab/netdoc-collector/commit/8e0d682ba53a182e8b3acbf6bf5e9516eca978ba))
* added discrimination between NX-OS and ACI switches ([8e0d682](https://github.com/NetDocLab/netdoc-collector/commit/8e0d682ba53a182e8b3acbf6bf5e9516eca978ba))


### Bug Fixes

* fixed bug that kept connections to devices open ([8e0d682](https://github.com/NetDocLab/netdoc-collector/commit/8e0d682ba53a182e8b3acbf6bf5e9516eca978ba))

## [0.7.2](https://github.com/NetDocLab/netdoc-collector/compare/v0.7.1...v0.7.2) (2026-08-17)


### Bug Fixes

* linting ([a0e17ee](https://github.com/NetDocLab/netdoc-collector/commit/a0e17ee2d283b4f021dcf73af665ce6d28aca94b))
* remove lab file ([770b5f5](https://github.com/NetDocLab/netdoc-collector/commit/770b5f56a940eedc8ab6874e6bb1750efc8772b2))
* update SDK ([8789453](https://github.com/NetDocLab/netdoc-collector/commit/8789453463100b3cb77e18eff10bc5ef4ee84973))
* verify certs by default ([b998069](https://github.com/NetDocLab/netdoc-collector/commit/b9980697aaa71f83a1a47adb58d50a53026ae170))

## [0.7.1](https://github.com/NetDocLab/netdoc-collector/compare/v0.7.0...v0.7.1) (2026-07-31)


### Bug Fixes

* update SDK and test failed device collect ([0114f7c](https://github.com/NetDocLab/netdoc-collector/commit/0114f7c961bb11b63850649ef28815886828677b))

## [0.7.0](https://github.com/NetDocLab/netdoc-collector/compare/v0.6.6...v0.7.0) (2026-07-30)


### Bug Fixes

* fix device import from scan ([dae5529](https://github.com/NetDocLab/netdoc-collector/commit/dae55297ef19a843b25abea7a21dc28d5198ccd3))
* fix doc. stand-alone scan ([26a35f5](https://github.com/NetDocLab/netdoc-collector/commit/26a35f503ba3cbc1af7655fd9b4285fa32eed7b6))
* fix scan/collect parallelism ([51d86d5](https://github.com/NetDocLab/netdoc-collector/commit/51d86d59cc12f7aa09a93405e41c8522ad69177c))
* improve raw_payload detection ([9866474](https://github.com/NetDocLab/netdoc-collector/commit/98664740d6d0983034427d179358b7abb65e02ab))
* improve result after scan ([0797e57](https://github.com/NetDocLab/netdoc-collector/commit/0797e5775c8ee674cd292eba5dff9e07967987d6))
* linting ([4e4d356](https://github.com/NetDocLab/netdoc-collector/commit/4e4d356c23e392ffd4fa17cf70f7a464e038ba39))
* linting ([fdd7845](https://github.com/NetDocLab/netdoc-collector/commit/fdd78451746892acaf337d3dcc044fedb1f8fc70))
* linting ([2e60fc3](https://github.com/NetDocLab/netdoc-collector/commit/2e60fc3bb81b15e9957c1d39e4ce5643db9a8cdd))
* pass if output dir does not exist ([3e7401a](https://github.com/NetDocLab/netdoc-collector/commit/3e7401acb2ec4a1b24430821cfe340aa4871b235))
* update makefile ([94ee78a](https://github.com/NetDocLab/netdoc-collector/commit/94ee78aa119df84afc486e676aa888d9a1f9c383))
* update poetry lock ([534a773](https://github.com/NetDocLab/netdoc-collector/commit/534a7736a79ac34085fef3caf1b5210c49a5bad4))
* update sbom ([1f9ec89](https://github.com/NetDocLab/netdoc-collector/commit/1f9ec8934c24e7707c771a16f1fe8af099bef40c))

## [0.6.6](https://github.com/NetDocLab/netdoc-collector/compare/v0.6.5...v0.6.6) (2026-07-19)


### Bug Fixes

* linting ([ec33355](https://github.com/NetDocLab/netdoc-collector/commit/ec333552b6bb9161e5b44d9675c5a14da285fc5a))
* update sdk ([b4d561c](https://github.com/NetDocLab/netdoc-collector/commit/b4d561c03d7255f662806f7186c5813cb0c912ab))

## [0.6.5](https://github.com/NetDocLab/netdoc-collector/compare/v0.6.4...v0.6.5) (2026-07-17)


### Bug Fixes

* update poetry lock ([5a41ab9](https://github.com/NetDocLab/netdoc-collector/commit/5a41ab902ac2a85ae6bf9647d28c4a6eea958b97))
* update sdk version and tests ([04de70a](https://github.com/NetDocLab/netdoc-collector/commit/04de70a54b7ae3307697a73ad1e2feae816c2c97))

## [0.6.4](https://github.com/NetDocLab/netdoc-collector/compare/v0.6.3...v0.6.4) (2026-07-13)


### Bug Fixes

* add show interface status on nxos ([2c43bfb](https://github.com/NetDocLab/netdoc-collector/commit/2c43bfb62d1d5c91cedf44edc16328cd752b55b3))
* add show stp summary on nexus ([f9bcfbb](https://github.com/NetDocLab/netdoc-collector/commit/f9bcfbb0aaa1e216b7e2c068db0624b11013e5e7))

## [0.6.3](https://github.com/NetDocLab/netdoc-collector/compare/v0.6.2...v0.6.3) (2026-07-10)


### Bug Fixes

* support insecure certificates ([9bb8afb](https://github.com/NetDocLab/netdoc-collector/commit/9bb8afb0f735378417c0f9c9b1e6b37d231c5dd5))
* support insecure certificates ([b8be945](https://github.com/NetDocLab/netdoc-collector/commit/b8be94583cc1b57d9015c6fa68a50dd13f6b3fe9))

## [0.6.2](https://github.com/NetDocLab/netdoc-collector/compare/v0.6.1...v0.6.2) (2026-07-10)


### Bug Fixes

* add additional commands ([3b59277](https://github.com/NetDocLab/netdoc-collector/commit/3b5927769ae5d312305323a5d771559a3f9a5567))
* force paramiko 4 for legacy devices ([f751903](https://github.com/NetDocLab/netdoc-collector/commit/f7519038b4a926c39f89ae26b91cec1921546656))

## [0.6.1](https://github.com/NetDocLab/netdoc-collector/compare/v0.6.0...v0.6.1) (2026-07-08)


### Bug Fixes

* consolidate nxos command ([2a8b22d](https://github.com/NetDocLab/netdoc-collector/commit/2a8b22da1cd2d341c9676be2ded7ebaa3c066397))
* fix race, improve ipaddress exception ([8192418](https://github.com/NetDocLab/netdoc-collector/commit/8192418eca46e2d2420c18f112c767f21a16680d))
* improve slugify, add tests ([fe9a43b](https://github.com/NetDocLab/netdoc-collector/commit/fe9a43bbc96b7b7cc154091f084759a9e2281db9))
* update SDK and NX-OS collector and tests ([158a491](https://github.com/NetDocLab/netdoc-collector/commit/158a4916e6b7e8d30b2aede115d58a1c3140c9a3))

## [0.6.0](https://github.com/NetDocLab/netdoc-collector/compare/v0.5.0...v0.6.0) (2026-07-05)


### Bug Fixes

* improve ci/cd ([2706e42](https://github.com/NetDocLab/netdoc-collector/commit/2706e42d8674dfc59c9fc8df9b172a7802ee9d0f))
* linting and docs ([0126784](https://github.com/NetDocLab/netdoc-collector/commit/012678447ab50ac7946852fbc8b2df2ce4edc6ab))
* update SDK ([50a9ffe](https://github.com/NetDocLab/netdoc-collector/commit/50a9ffe8905635e0108ece6d28af25948e4bc674))
* upload logs (main and tasks) ([22af749](https://github.com/NetDocLab/netdoc-collector/commit/22af7490df227aed158c45ec578fbe779897ab07))
* upload logs per each task ([6816be5](https://github.com/NetDocLab/netdoc-collector/commit/6816be53fb0f1561ce0d8fefe192ee02e2ac6e90))

## [0.5.0](https://github.com/NetDocLab/netdoc-collector/compare/v0.4.3...v0.5.0) (2026-06-20)


### Bug Fixes

* decrease coverage ([49cf304](https://github.com/NetDocLab/netdoc-collector/commit/49cf304f1054e8df667b175936dbf5acdaa22f31))
* decrease coverage level to run the workflow ([4d518ca](https://github.com/NetDocLab/netdoc-collector/commit/4d518ca73cbe69a44fe65dc1aafcc63b403451ce))
* fix ci tests ([a318d67](https://github.com/NetDocLab/netdoc-collector/commit/a318d67f0deafa9ccb34bb5a26531e196359aca1))
* update cryptography==48.0.1 ([2fbfa1b](https://github.com/NetDocLab/netdoc-collector/commit/2fbfa1b9ad0fd88bead375bb79389e4cdf201eb4))
* update poetry.lock ([b67e948](https://github.com/NetDocLab/netdoc-collector/commit/b67e948797d12441c91319034f511ea45727b3fd))

## [0.4.3](https://github.com/NetDocLab/netdoc-collector/compare/v0.4.2...v0.4.3) (2026-06-12)


### Bug Fixes

* fix privilege escalation ([de1964e](https://github.com/NetDocLab/netdoc-collector/commit/de1964e6f3d8e0f487c688fd91eca9021f4659ac))
* fix upload payload ([4d4d7d7](https://github.com/NetDocLab/netdoc-collector/commit/4d4d7d77f080da2e5ef16b14300f97a251ce0a39))
* fix upload payload ([db31485](https://github.com/NetDocLab/netdoc-collector/commit/db31485e26ae94b720b17ac5da703f9d6f636f01))

## [0.4.2](https://github.com/NetDocLab/netdoc-collector/compare/v0.4.1...v0.4.2) (2026-06-10)


### Bug Fixes

* add log after upload has been completed ([0decfa5](https://github.com/NetDocLab/netdoc-collector/commit/0decfa5c62240d825b38320b0ca078b5abde7a16))
* fix main and base to upload parsed log ([55ced21](https://github.com/NetDocLab/netdoc-collector/commit/55ced2138995690a68154cf823c4baa8d1889358))
* fix upload function ([b5670a2](https://github.com/NetDocLab/netdoc-collector/commit/b5670a201fa4b88056ea1dbc4801f500ed52702d))
* update plugins to send parsed output ([501162b](https://github.com/NetDocLab/netdoc-collector/commit/501162bb2ce72f7a7af5a1aa970e1109fcf2a923))
* upload parsed_output to backend ([67148c6](https://github.com/NetDocLab/netdoc-collector/commit/67148c69d1e93e5a20b6bc09b448f13856790ec4))

## [0.4.1](https://github.com/NetDocLab/netdoc-collector/compare/v0.4.0...v0.4.1) (2026-06-09)


### Bug Fixes

* improve scanner performance and logging ([f658d4b](https://github.com/NetDocLab/netdoc-collector/commit/f658d4ba5bd3194a671293394ead0900c12ae49e))
* trigger exit on heartbeat task ([6899897](https://github.com/NetDocLab/netdoc-collector/commit/6899897dda0400cdbf4b9076092530b16794e992))
* update sdk ([f428aab](https://github.com/NetDocLab/netdoc-collector/commit/f428aab8d7f3e182bd11f063177c315c9ce8f3b5))
* update sdk functions ([66d5f49](https://github.com/NetDocLab/netdoc-collector/commit/66d5f49040449859f4db6d6bd124de486dcd45d9))

## [0.4.0](https://github.com/NetDocLab/netdoc-collector/compare/v0.3.0...v0.4.0) (2026-06-07)


### Bug Fixes

* adjust SDK for managed mode ([f164947](https://github.com/NetDocLab/netdoc-collector/commit/f1649473e6a395213b964acbb600745f38f79147))
* fix plugins ([633e112](https://github.com/NetDocLab/netdoc-collector/commit/633e112115cbe073f2ccb17836df4f4b8766e0b4))


### Documentation

* update doc ([2a8f88f](https://github.com/NetDocLab/netdoc-collector/commit/2a8f88f79879aa26b9f550e227a5cee12a34358c))
* update readme ([5c73de0](https://github.com/NetDocLab/netdoc-collector/commit/5c73de046fa89a6d84f8a9e76566141d629c2983))

## [0.3.0](https://github.com/NetDocLab/netdoc-collector/compare/v0.2.2...v0.3.0) (2026-06-05)


### Bug Fixes

* fix scanner ([4a78050](https://github.com/NetDocLab/netdoc-collector/commit/4a78050e321cf586c294dc0fb612e6845c46ab19))
* json linting ([724fa23](https://github.com/NetDocLab/netdoc-collector/commit/724fa23cc06c233ecd96cc7597a0f28d5145eb8c))

## [0.2.2](https://github.com/NetDocLab/netdoc-collector/compare/v0.2.1...v0.2.2) (2026-05-26)


### Bug Fixes

* environment ([dbaac12](https://github.com/NetDocLab/netdoc-collector/commit/dbaac129c8923fc2a379c5de8e36f53e42879233))
* linting ([2a3a93b](https://github.com/NetDocLab/netdoc-collector/commit/2a3a93bc895f2f4284739544e075d64a72aeedcd))
