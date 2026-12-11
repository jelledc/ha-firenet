# Home Assistant brand icons for a custom integration, without home-assistant/brands

Research for GitHub issue #11 of the `firenet` integration. Written 2026-12-11.

Question: can `custom_components/firenet/` ship its own icon so Home Assistant shows it in the integrations list, on the device page and in the config flow, without a pull request to [home-assistant/brands](https://github.com/home-assistant/brands)? And does the HACS action's `brands` check pass when it does? The versions that matter are 2026.10.4 (pinned by the tests in `uv.lock`) and 2026.12.2 (the dev instance in the README).

Each claim is labelled:

- **[confirmed]**: seen in source code at a pinned tag or commit, or in official developer docs.
- **[inferred]**: my reading of that source. Nobody has tested it against this integration.

## TL;DR

- **Yes, on both 2026.10.4 and 2026.12.2.** It has worked since **Home Assistant 2026.3.0**. Put PNG files in `custom_components/firenet/brand/` (singular `brand`). No `manifest.json` key is needed. [confirmed, §1–§2]
- **What to ship:** `brand/icon.png` at 256×256 and `brand/icon@2x.png` at 512×512, both square PNGs. Add `dark_icon.png` / `dark_icon@2x.png` only if the icon needs a dark-theme version. Add `logo.png` / `logo@2x.png` only if the logo is not square. Every missing file falls back along a fixed chain, ending at `icon.png`. [confirmed, §2]
- **How it works:** since 2026.3 the frontend never loads brand images from `brands.home-assistant.io` directly. It asks the core for `/api/brands/integration/<domain>/<image>?token=…`. The core `brands` system integration, which is set up by default, first looks in the custom integration's `brand/` folder. Only if the file isn't there does it fall back to the CDN (with a 30-day disk cache), and then to a placeholder. **A local file always beats the CDN.** [confirmed, §1]
- **HACS `brands` check: it passes** once `custom_components/firenet/brand/icon.png` exists in the pushed tree. The validator first looks for that exact path and returns early if it's there; only otherwise does it require the domain in `brands.home-assistant.io/domains.json`. So `brands` can be dropped from `ignore:` in `ci.yml`. Keep `topics` ignored. [confirmed, §3]
- **hassfest** (`home-assistant/actions/hassfest@master`, which runs the current dev image) has validated `brand/` folders since 2026-11-03: allowed file names, PNG format, exact sizes, `@2x` needing its 1x companion, and no file identical to its fallback. For custom integrations these are **warnings, not errors**. [confirmed, §3]
- **Caveats:**
  - Adding a `brand/` folder to an integration that is already loaded needs a **restart**. Changing the files inside an existing folder does not. [confirmed + inferred, §4]
  - The old **HACS 2.0.5 UI** (what a 2026.10.4 user runs) loads icons straight from the CDN, so it shows the placeholder for `firenet`. The built-in **Marketplace** in 2026.11+ (which replaces HACS) and its update entity use the local folder. [confirmed, §4]

## 0. Sources

All links are pinned to a tag or commit.

| Ref | Repository | What it is | Tag / commit |
|---|---|---|---|
| **C10** | [home-assistant/core](https://github.com/home-assistant/core) | Core at the version the tests pin | `2026.10.4` = [`357cae5`](https://github.com/home-assistant/core/tree/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b) |
| **C12** | home-assistant/core | Core on the dev instance | `2026.12.2` = [`9bb855b`](https://github.com/home-assistant/core/tree/9bb855bb1b7c3ac0427c71e3f6a77af9b6a27dcd) |
| **C3** | home-assistant/core | First release with the feature | `2026.3.0` = [`2f9faa5`](https://github.com/home-assistant/core/tree/2f9faa53a110f6acaf3b0e2216573bdf2a957388) |
| **PR** | home-assistant/core [#163960](https://github.com/home-assistant/core/pull/163960) | "Add brands system integration to proxy brand images through local API", merged 2026-02-25 | merge [`2e34d4d`](https://github.com/home-assistant/core/commit/2e34d4d3a6a2ffddb4c678ec38ecee5486bbc355) |
| **F10** | [home-assistant/frontend](https://github.com/home-assistant/frontend) | Frontend that C10 pins (`home-assistant-frontend==20260930.5`) | `20260930.5` = [`901c0a6`](https://github.com/home-assistant/frontend/tree/901c0a61ad44c7f52f50a986f6b5a81371f97a0a) |
| **F12** | home-assistant/frontend | Frontend that C12 pins (`home-assistant-frontend==20261125.5`) | `20261125.5` = [`da96e34`](https://github.com/home-assistant/frontend/tree/da96e343e71a4b6eebcff664a3e6b1eedcc91d48) |
| **DD** | [home-assistant/developers.home-assistant](https://github.com/home-assistant/developers.home-assistant) | Developer docs and the 2026-02-24 blog post (docs PR [#2975](https://github.com/home-assistant/developers.home-assistant/pull/2975)) | [`50b5188`](https://github.com/home-assistant/developers.home-assistant/tree/50b518898989b67bb76b69827f227aa6f0acd32a) |
| **BR** | [home-assistant/brands](https://github.com/home-assistant/brands) | Brands repo README: image spec, CDN paths | [`8e80ea6`](https://github.com/home-assistant/brands/tree/8e80ea659eafd9e6ad2254745a386991a49db36c) |
| **HI** | [hacs/integration](https://github.com/hacs/integration) | HACS, its validators and the action's code | [`79c9f2a`](https://github.com/hacs/integration/tree/79c9f2a436a03dc38e5ed91defa1b8421bacd396) (main, 2026-11-30) |
| **HA** | [hacs/action](https://github.com/hacs/action) | Thin wrapper that runs `ghcr.io/hacs/action:main` | [`1ebf01c`](https://github.com/hacs/action/tree/1ebf01c408f29afcb6406bd431bc98fd8cbb15aa) |
| **HF** | [hacs/frontend](https://github.com/hacs/frontend) | HACS panel UI | [`d97dce0`](https://github.com/hacs/frontend/tree/d97dce047de482e6993419aa898f2267cfb5a152) |
| **HD** | [hacs/documentation](https://github.com/hacs/documentation) | hacs.xyz docs | [`4f06a5b`](https://github.com/hacs/documentation/tree/4f06a5bd11088a21a453fdcb3eda1603353e6c8a) |
| **AC** | [home-assistant/actions](https://github.com/home-assistant/actions) | `hassfest` GitHub action | [`9e9565e`](https://github.com/home-assistant/actions/tree/9e9565e68f5a70d874202871f4c4064d23814235) |

## 1. How brand image URLs are resolved

### 1.1 History

- Before 2026.3, the browser loaded brand images straight from `https://brands.home-assistant.io/…`. A custom integration only had an icon if it was in `custom_integrations/` of home-assistant/brands. [confirmed: [DD `brand_images.md#L33-L35`](https://github.com/home-assistant/developers.home-assistant/blob/50b518898989b67bb76b69827f227aa6f0acd32a/docs/core/integration/brand_images.md?plain=1#L33-L35); the old `brandsUrl` survives in [HF's frontend submodule `brands-url.ts#L16-L19`](https://github.com/home-assistant/frontend/blob/3ffbd435e0e5cf23872057187f3da53bb62441a2/src/util/brands-url.ts#L16-L19)]
- [PR #163960](https://github.com/home-assistant/core/pull/163960) (merged 2026-02-25, first shipped in **2026.3.0**) added a `brands` system integration that proxies all brand images through the local API. The PR says it "enables custom integrations to ship their own brand images via a local `brand` directory" and that "local brand images take priority over CDN images". It closes architecture discussion [home-assistant/architecture#1321](https://github.com/home-assistant/architecture/discussions/1321). Companion PRs: frontend [#29799](https://github.com/home-assistant/frontend/pull/29799) and developer docs [#2975](https://github.com/home-assistant/developers.home-assistant/pull/2975). [confirmed: PR body. Release: `compare 2e34d4d...2026.2.3` is "behind" and `...2026.3.0b0` is "ahead"; [C3 `components/brands/`](https://github.com/home-assistant/core/tree/2f9faa53a110f6acaf3b0e2216573bdf2a957388/homeassistant/components/brands) exists]
- The developer blog post "Custom integrations can now ship their own brand images" says: "Starting with Home Assistant 2026.3 … just drop your images in a `brand/` folder and they show up in the UI." [confirmed: [DD blog `2026-02-24-brands-proxy-api.md#L5-L30`](https://github.com/home-assistant/developers.home-assistant/blob/50b518898989b67bb76b69827f227aa6f0acd32a/blog/2026-02-24-brands-proxy-api.md?plain=1#L5-L30)]
- The brands repo now calls its `custom_integrations` folder "Legacy". [confirmed: [BR `README.md#L18-L19`](https://github.com/home-assistant/brands/blob/8e80ea659eafd9e6ad2254745a386991a49db36c/README.md?plain=1#L18-L19)]

### 1.2 Frontend (F10 and F12)

- `brandsUrl()` returns `/api/brands/integration/<domain>/[dark_]<type>.png?token=<token>`, built on the HA origin. It returns `""` (no request at all) until the token is available. `type` is one of `icon`, `logo`, `icon@2x`, `logo@2x`; `darkOptimized` adds the `dark_` prefix. [confirmed: [F10 `src/util/brands-url.ts#L79-L102`](https://github.com/home-assistant/frontend/blob/901c0a61ad44c7f52f50a986f6b5a81371f97a0a/src/util/brands-url.ts#L79-L102); [F12 `src/util/brands-url.ts#L98-L136`](https://github.com/home-assistant/frontend/blob/da96e343e71a4b6eebcff664a3e6b1eedcc91d48/src/util/brands-url.ts#L98-L136)]
- The token comes from the `brands/access_token` WebSocket command and is re-fetched every 30 minutes. [confirmed: [F12 `brands-url.ts#L23-L68`](https://github.com/home-assistant/frontend/blob/da96e343e71a4b6eebcff664a3e6b1eedcc91d48/src/util/brands-url.ts#L23-L68)]
- F12 adds `marketplaceBrandsUrl()` (`/api/brands/marketplace/…`), which only the Marketplace panel uses. [confirmed: [F12 `brands-url.ts#L127-L136`](https://github.com/home-assistant/frontend/blob/da96e343e71a4b6eebcff664a3e6b1eedcc91d48/src/util/brands-url.ts#L127-L136), [F12 `panels/marketplace/tools/repository-icon.ts`](https://github.com/home-assistant/frontend/blob/da96e343e71a4b6eebcff664a3e6b1eedcc91d48/src/panels/marketplace/tools/repository-icon.ts)]
- The places issue #11 cares about all call `brandsUrl()`:

  | Place | Image | F12 |
  |---|---|---|
  | Integrations list card | `icon` | [`ha-integration-card.ts#L145`](https://github.com/home-assistant/frontend/blob/da96e343e71a4b6eebcff664a3e6b1eedcc91d48/src/panels/config/integrations/ha-integration-card.ts#L145) (F10: [`ha-integration-card-header.ts#L55`](https://github.com/home-assistant/frontend/blob/901c0a61ad44c7f52f50a986f6b5a81371f97a0a/src/panels/config/integrations/ha-integration-card-header.ts#L55)) |
  | Integration page header | `icon@2x` | [`ha-config-integration-page.ts#L590`](https://github.com/home-assistant/frontend/blob/da96e343e71a4b6eebcff664a3e6b1eedcc91d48/src/panels/config/integrations/ha-config-integration-page.ts#L590) |
  | Device page | `icon` and `logo` | [`ha-config-device-page.ts#L439`](https://github.com/home-assistant/frontend/blob/da96e343e71a4b6eebcff664a3e6b1eedcc91d48/src/panels/config/devices/ha-config-device-page.ts#L439), [`#L1028-L1031`](https://github.com/home-assistant/frontend/blob/da96e343e71a4b6eebcff664a3e6b1eedcc91d48/src/panels/config/devices/ha-config-device-page.ts#L1028-L1031) |
  | Config flow "created" step | `icon` | [`step-flow-create-entry.ts#L215`](https://github.com/home-assistant/frontend/blob/da96e343e71a4b6eebcff664a3e6b1eedcc91d48/src/dialogs/config-flow/step-flow-create-entry.ts#L215) |
  | "Add integration" picker (`ha-domain-icon` with `brandFallback`) | `icon` | [`ha-domain-icon.ts#L103`](https://github.com/home-assistant/frontend/blob/da96e343e71a4b6eebcff664a3e6b1eedcc91d48/src/components/ha-domain-icon.ts#L103) |

  [confirmed. The same files call `brandsUrl()` in F10; only the line numbers differ]

### 1.3 Core: the `brands` integration (C10 and C12)

- `brands` is in `DEFAULT_INTEGRATIONS` ("set up unless recovery mode is activated"), so no user configuration is needed. [confirmed: [C10 `bootstrap.py#L214-L222`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/bootstrap.py#L214-L222)]
- `BrandsIntegrationView` serves `/api/brands/integration/{domain}/{image}`. It authenticates with a session or a `?token=`, and returns 404 unless `image` is one of the eight allowed names. Then it resolves in this order:
  1. the custom integration's own files;
  2. the disk cache or the CDN `https://brands.home-assistant.io/brands/<domain>/<image>`;
  3. the placeholder (unless `?placeholder=no`).

  [confirmed: [C10 `components/brands/__init__.py#L243-L273`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/components/brands/__init__.py#L243-L273); [C12 same file `#L244-L275`](https://github.com/home-assistant/core/blob/9bb855bb1b7c3ac0427c71e3f6a77af9b6a27dcd/homeassistant/components/brands/__init__.py#L244-L275)]
- Step 1, `_serve_from_custom_integration`, only applies to an integration returned by `async_get_custom_components` (so only `custom_components/`, never a core one). The integration must have `has_branding`. The file is read from `<integration.file_path>/brand/` through the fallback chain. [confirmed: [C10 `__init__.py#L99-L105`, `#L136-L156`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/components/brands/__init__.py#L99-L156)]
- `Integration.has_branding` is `"brand" in self._top_level_files`. `_top_level_files` is the `os.listdir()` of the integration folder, taken when the integration is resolved. [confirmed: [C10 `loader.py#L702-L708`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/loader.py#L702-L708), [`#L902-L905`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/loader.py#L902-L905); [C12 `loader.py#L1032-L1035`](https://github.com/home-assistant/core/blob/9bb855bb1b7c3ac0427c71e3f6a77af9b6a27dcd/homeassistant/loader.py#L1032-L1035)]
- Responses are the raw file bytes with `content_type="image/png"`. The core does no resizing or format conversion. [confirmed: [C10 `__init__.py#L234-L240`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/components/brands/__init__.py#L234-L240)]
- **The integration view is the same in 2026.10.4 and 2026.12.2.** The only diff between the two `components/brands/` folders is the new `BrandsMarketplaceView` in C12. [confirmed: `diff` of both trees]
  - 2026.10.0 briefly shipped [#182217](https://github.com/home-assistant/core/pull/182217), which changed only the CDN lookup in step 2. It was reverted by [#185535](https://github.com/home-assistant/core/pull/185535) before 2026.10.4. Step 1 was untouched. [confirmed: diff of `__init__.py` between `2026.10.0` and `2026.10.4`]

## 2. Folder, file names, sizes, manifest

- **Folder:** `custom_components/<domain>/brand/`, singular. For this repo that is `custom_components/firenet/brand/`. [confirmed: [C10 `__init__.py#L148`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/components/brands/__init__.py#L148); [DD `brand_images.md#L35-L36`](https://github.com/home-assistant/developers.home-assistant/blob/50b518898989b67bb76b69827f227aa6f0acd32a/docs/core/integration/brand_images.md?plain=1#L35-L36); [DD `creating_integration_file_structure.md#L39-L42`](https://github.com/home-assistant/developers.home-assistant/blob/50b518898989b67bb76b69827f227aa6f0acd32a/docs/creating_integration_file_structure.md?plain=1#L39-L42)]
- **No `manifest.json` key.** Detection is purely the presence of the `brand` entry in the folder listing. [confirmed: `has_branding` above; the blog says "no extra configuration needed"]
- **Allowed names:** `icon.png`, `icon@2x.png`, `logo.png`, `logo@2x.png`, and a `dark_` variant of each. Any other name gets a 404. [confirmed: [C10 `components/brands/const.py#L27-L38`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/components/brands/const.py#L27-L38)]
- **Fallback chain:** "mirroring the brands CDN build logic". [confirmed: [C10 `const.py#L40-L55`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/components/brands/const.py#L40-L55)]

  | Requested | Tried after it, in order |
  |---|---|
  | `logo.png` | `icon.png` |
  | `icon@2x.png` | `icon.png` |
  | `logo@2x.png` | `logo.png`, `icon.png` |
  | `dark_icon.png` | `icon.png` |
  | `dark_logo.png` | `dark_icon.png`, `logo.png`, `icon.png` |
  | `dark_icon@2x.png` | `icon@2x.png`, `icon.png` |
  | `dark_logo@2x.png` | `dark_icon@2x.png`, `logo@2x.png`, `logo.png`, `icon.png` |

  So `icon.png` alone already gives an image everywhere. [confirmed]
- **Override vs. fallback:** local always wins. Step 1 returns before the CDN is consulted, and the developer docs say "Local brand images take precedence over images from the brands repository". If a requested file and its whole fallback chain are missing locally, the view falls through to the CDN and then the placeholder. [confirmed: [C10 `__init__.py#L263-L273`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/components/brands/__init__.py#L263-L273); [DD `brand_images.md#L38`](https://github.com/home-assistant/developers.home-assistant/blob/50b518898989b67bb76b69827f227aa6f0acd32a/docs/core/integration/brand_images.md?plain=1#L38)]
  - `firenet` has no entry on the CDN today: `domains.json` lists it in none of `brands`/`core`/`custom`/`thread`, and `https://brands.home-assistant.io/firenet/icon.png` answers 404 (checked 2026-12-11). No core integration uses the domain at C12. [confirmed]
- **Sizes and format** (the brands-repo spec, which hassfest now applies to `brand/` folders as well):
  - Icons: 1:1, `icon.png` 256×256, `icon@2x.png` 512×512.
  - Logos: shortest side 128–256 px (1x) and 256–512 px (2x).
  - PNG, trimmed, transparent background preferred, losslessly compressed, interlaced preferred. `dark_` variants follow the same rules.
  - Custom integrations "must not use Home Assistant branded images".

  [confirmed: [BR `README.md#L135-L170`](https://github.com/home-assistant/brands/blob/8e80ea659eafd9e6ad2254745a386991a49db36c/README.md?plain=1#L135-L170); [C12 `packages/hassfest/hassfest/brand_images.py#L37-L39`](https://github.com/home-assistant/core/blob/9bb855bb1b7c3ac0427c71e3f6a77af9b6a27dcd/packages/hassfest/hassfest/brand_images.py#L37-L39)]
- **Logo vs. icon:** icons are square and used where space is tight. Logos are rectangular and used on the device page (`type: "logo"`). If the logo is the same square image, ship no `logo*` files; they fall back to the icon (BR: "only add the icon images"). [confirmed: [DD `brand_images.md#L5-L7`](https://github.com/home-assistant/developers.home-assistant/blob/50b518898989b67bb76b69827f227aa6f0acd32a/docs/core/integration/brand_images.md?plain=1#L5-L7); [BR `README.md#L172-L175`](https://github.com/home-assistant/brands/blob/8e80ea659eafd9e6ad2254745a386991a49db36c/README.md?plain=1#L172-L175)]
- **Recommended set for firenet:** `brand/icon.png` (256²) and `brand/icon@2x.png` (512²). The integration page header asks for `icon@2x`; without that file it gets the 256 px `icon.png` scaled up. [inferred from §1.2 and the fallback table]

## 3. CI checks

### 3.1 HACS action `brands` check

- `hacs/action` is a wrapper. Its `action.yml` runs `docker://ghcr.io/hacs/action:main`. That image is built from `hacs/integration` on every push to `main` that touches `custom_components/**` or `action/**`. [confirmed: [HA `action.yml`](https://github.com/hacs/action/blob/1ebf01c408f29afcb6406bd431bc98fd8cbb15aa/action.yml); [HI `.github/workflows/action-container.yml#L3-L13`](https://github.com/hacs/integration/blob/79c9f2a436a03dc38e5ed91defa1b8421bacd396/.github/workflows/action-container.yml#L3-L13)]
- **What the check tests:**
  - For an integration whose content is not in the repo root, it checks whether `custom_components/<name>/brand/icon.png` is in the repository tree. If it is, the check passes ("The repository contains brands assets").
  - Only otherwise does it fetch `https://brands.home-assistant.io/domains.json` and fail if the domain is not in `custom`.
  - It checks only that the file exists. It does not check size, format, or any other file.

  [confirmed: [HI `custom_components/hacs/validate/brands.py#L27-L56`](https://github.com/hacs/integration/blob/79c9f2a436a03dc38e5ed91defa1b8421bacd396/custom_components/hacs/validate/brands.py#L27-L56); added in [`ba1100f`](https://github.com/hacs/integration/commit/ba1100f553) "Allow local brands assets in the brands validator (#5128)", 2026-02-28]
- `content.path.remote` is `custom_components/<first dir under custom_components>`, so for this repo the path checked is `custom_components/firenet/brand/icon.png`. [confirmed: [HI `repositories/integration.py#L79-L91`](https://github.com/hacs/integration/blob/79c9f2a436a03dc38e5ed91defa1b8421bacd396/custom_components/hacs/repositories/integration.py#L79-L91)]
- The tree it inspects is the one at the pushed ref: the PR head ref, the pushed branch, or a tag. No checkout is needed. [confirmed: [HI `action/action.py#L122-L136`](https://github.com/hacs/integration/blob/79c9f2a436a03dc38e5ed91defa1b8421bacd396/action/action.py#L122-L136)]
- The hacs.xyz docs say the same: "Checks that your integration has a brand directory with at least an `icon.png` file. If it doesn't, it falls back to checking the domain in home-assistant/brands." Publishing docs: "You must provide brand assets … adding a `brand` directory … with at least an `icon.png`." [confirmed: [HD `publish/include.md#L55-L60`](https://github.com/hacs/documentation/blob/4f06a5bd11088a21a453fdcb3eda1603353e6c8a/source/docs/publish/include.md?plain=1#L55-L60); [HD `publish/integration.md#L64-L66`](https://github.com/hacs/documentation/blob/4f06a5bd11088a21a453fdcb3eda1603353e6c8a/source/docs/publish/integration.md?plain=1#L64-L66)]
- **Verdict:** with `custom_components/firenet/brand/icon.png` committed, `brands` can come out of `ignore:` in `.github/workflows/ci.yml` and the check should pass [inferred]. Local brand files do not make the repo appear in any public listing, so the comment's reason for ignoring `brands` no longer holds. The reason for ignoring `topics` still does. That check fails when the repo has no GitHub topics ([HI `validate/topics.py`](https://github.com/hacs/integration/blob/79c9f2a436a03dc38e5ed91defa1b8421bacd396/custom_components/hacs/validate/topics.py)). [confirmed]

### 3.2 hassfest

- C12 hassfest has a `brand_images` plugin (core [#187957](https://github.com/home-assistant/core/pull/187957), 2026-11-03). For any integration with a `brand/` directory it reports:
  - non-files, and names outside the allowed eight;
  - non-PNGs (it checks the PNG signature and IHDR header);
  - the wrong size;
  - an `@2x` file without its 1x companion;
  - a file byte-identical to the fallback that would be served anyway.

  [confirmed: [C12 `packages/hassfest/hassfest/brand_images.py#L42-L156`](https://github.com/home-assistant/core/blob/9bb855bb1b7c3ac0427c71e3f6a77af9b6a27dcd/packages/hassfest/hassfest/brand_images.py#L42-L156)]
- **For custom integrations these are warnings:** `integration.add_warning_or_error(not integration.core, …)`, "so existing repositories don't start failing". [confirmed: [same file `#L42-L47`](https://github.com/home-assistant/core/blob/9bb855bb1b7c3ac0427c71e3f6a77af9b6a27dcd/packages/hassfest/hassfest/brand_images.py#L42-L47)]
- The repo's CI uses `home-assistant/actions/hassfest@master`, which runs `ghcr.io/home-assistant/hassfest` (untagged, so latest). [confirmed: [AC `hassfest/action.yml`](https://github.com/home-assistant/actions/blob/9e9565e68f5a70d874202871f4c4064d23814235/hassfest/action.yml)] I assume that image is built from core's dev branch and so includes this plugin. [inferred]
- Consequence: don't ship a `dark_icon.png` or `logo.png` that is identical to `icon.png`, or hassfest warns about it. [confirmed]

## 4. Caveats

- **Restart.**
  - `has_branding` is a `cached_property` on an `Integration` resolved from a one-time `os.listdir`. The list of custom integrations is cached in `hass.data` too. So a `brand/` folder added to an already-loaded integration is not seen until a restart. [confirmed: [C10 `loader.py#L334-L350`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/loader.py#L334-L350), [`#L902-L905`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/loader.py#L902-L905)]
  - Image bytes are read from disk on every request, with no in-memory cache of local files. So replacing files in an existing `brand/` folder takes effect without a restart. [confirmed: [C10 `__init__.py#L150-L156`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/components/brands/__init__.py#L150-L156)]
  - In practice, updating a custom integration through HACS or the Marketplace means a restart anyway. [inferred]
- **Caching.**
  - The 30-day disk cache (`CACHE_TTL`) and the cached-404 markers apply only to CDN fetches, never to local files. [confirmed: [C10 `__init__.py#L158-L224`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/components/brands/__init__.py#L158-L224), [`const.py#L17`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/components/brands/const.py#L17)]
  - The response sets no `Cache-Control`. The URL carries a token that rotates every 30 minutes (`TOKEN_CHANGE_INTERVAL`), so a browser-cached old icon lasts at most until the next token. A hard reload clears it sooner. [inferred from [C10 `const.py#L20`](https://github.com/home-assistant/core/blob/357cae5c598dfcd7a0ea7dc5b1facccd4ec6037b/homeassistant/components/brands/const.py#L20) and `_build_response`]
- **Dark mode.**
  - The frontend requests `dark_icon.png` when the theme is dark, and the server falls back to `icon.png` if it's missing. Only ship a dark variant if the light icon is unreadable on a dark background. [confirmed: §1.2, §2]
  - The 2026.12 frontend has `darkBrandUrl()`, which rewrites a brand URL to its `dark_` variant. [confirmed: [F12 `brands-url.ts#L217-L225`](https://github.com/home-assistant/frontend/blob/da96e343e71a4b6eebcff664a3e6b1eedcc91d48/src/util/brands-url.ts#L217-L225)]
- **HACS's own UI on 2026.10.4 does *not* use the local folder.**
  - The last HACS release is 2.0.5 (2025-01-28; the latest hacs/frontend release is 20250128065759). Its dashboard calls `brandsUrl` from a home-assistant/frontend submodule pinned to [`3ffbd43`](https://github.com/home-assistant/frontend/blob/3ffbd435e0e5cf23872057187f3da53bb62441a2/src/util/brands-url.ts#L16-L19) (2025-01-09), which builds `https://brands.home-assistant.io/_/<domain>/icon.png`. [confirmed: [HF `src/dashboards/hacs-dashboard.ts#L42`, `#L330-L335`](https://github.com/hacs/frontend/blob/d97dce047de482e6993419aa898f2267cfb5a152/src/dashboards/hacs-dashboard.ts#L326-L337)]
  - HACS's update entity also hard-codes that CDN URL as `entity_picture`. [confirmed: [HI `custom_components/hacs/update.py#L71-L79`](https://github.com/hacs/integration/blob/79c9f2a436a03dc38e5ed91defa1b8421bacd396/custom_components/hacs/update.py#L71-L79)]
  - So inside the HACS panel, and on its update entity, `firenet` keeps the placeholder. HA's own Settings pages still show the local icon. [inferred]
- **On 2026.11+ (so 2026.12.2), HACS is replaced by the built-in Marketplace.**
  - Core [#183502](https://github.com/home-assistant/core/pull/183502) "brings HACS into Home Assistant as the Marketplace". It takes over existing HACS installs and removes the HACS integration. [confirmed: PR body; `components/marketplace/` exists at C12 and not at C10]
  - Its update entity's `entity_picture` is `/api/brands/integration/<domain>/icon.png`, "which prefers the icon an integration ships". [confirmed: [C12 `components/marketplace/update.py#L95-L104`](https://github.com/home-assistant/core/blob/9bb855bb1b7c3ac0427c71e3f6a77af9b6a27dcd/homeassistant/components/marketplace/update.py#L95-L104)]
  - Its panel uses `/api/brands/marketplace/…`. For an installed integration that view also serves the `brand/` folder first. For one that is not installed yet, it asks `brands.home-assistant.io/marketplace/<domain>/…`, which only covers integrations listed in the Marketplace catalog. `firenet` is a custom repository there, so it shows the placeholder until installed. [confirmed: [C12 `components/brands/__init__.py#L278-L318`](https://github.com/home-assistant/core/blob/9bb855bb1b7c3ac0427c71e3f6a77af9b6a27dcd/homeassistant/components/brands/__init__.py#L278-L318); [BR `README.md#L95-L114`](https://github.com/home-assistant/brands/blob/8e80ea659eafd9e6ad2254745a386991a49db36c/README.md?plain=1#L95-L114). The "placeholder until installed" part is inferred]
  - After an install, the Marketplace clears the loader's custom-components cache (`async_clear_custom_components_cache`). So a first install's `brand/` folder is picked up without a restart. [confirmed: [C12 `marketplace/repositories/integration.py#L404-L413`](https://github.com/home-assistant/core/blob/9bb855bb1b7c3ac0427c71e3f6a77af9b6a27dcd/homeassistant/components/marketplace/repositories/integration.py#L404-L413), [C12 `loader.py#L420-L429`](https://github.com/home-assistant/core/blob/9bb855bb1b7c3ac0427c71e3f6a77af9b6a27dcd/homeassistant/loader.py#L420-L429)]
- **Shipping the files.** HACS and the Marketplace download the whole `custom_components/firenet/` folder (this repo publishes no zip release), so `brand/` goes along. [inferred]
- **Core contribution.** If the integration ever moves into Core, the developer docs say to remove `brand/` and put the images in home-assistant/brands instead. The local lookup only applies to `custom_components`. [confirmed: [DD `brand_images.md#L40-L42`](https://github.com/home-assistant/developers.home-assistant/blob/50b518898989b67bb76b69827f227aa6f0acd32a/docs/core/integration/brand_images.md?plain=1#L40-L42)]
- **Tests.** Nothing in the integration code changes, so the pytest suite is unaffected. [inferred]

## Open questions

- **Not tested live.** Nobody has yet added a `brand/` folder to the 2026.12.2 dev instance and checked the integrations list, the device page and the config-flow "created" step. The source says it works; a one-time look after a restart would settle it.
- **Whether the `ghcr.io/hacs/action:main` image in use includes `ba1100f`.** Later `main` commits touched `custom_components/**`, which triggers a rebuild, so it almost certainly does. The only proof is a CI run after `brands` is dropped from `ignore:`.
- **Whether `ghcr.io/home-assistant/hassfest` is built from core `dev`.** I did not trace the image build. It only matters for whether the size and duplicate warnings show up in CI, and they are warnings either way.
- **A comment in the 2026.12 Marketplace view says "Images in the brands repository win over the ones an integration ships itself", but the code does the opposite** (local first, [C12 `#L298-L311`](https://github.com/home-assistant/core/blob/9bb855bb1b7c3ac0427c71e3f6a77af9b6a27dcd/homeassistant/components/brands/__init__.py#L298-L311)). It doesn't matter for `firenet`, which has no brands-repo entry.
