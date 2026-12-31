# Home Assistant integrations page

Source of <https://countparadox.github.io/ha-integrations/>.

## Adding an integration

Nothing needs editing here. The page is checked every hour against the public
repositories on this account, and a new integration appears by itself when its
repository:

- is public, not a fork and not archived,
- has `hacs.json` in the root,
- has `custom_components/<domain>/manifest.json`.

To show it straight away, open **Actions → Update the integrations page → Run
workflow**.

## Where the text comes from

| On the page | Source in the integration's repository |
| --- | --- |
| Name, version | `manifest.json` |
| Minimum Home Assistant version | `homeassistant` in `hacs.json` |
| Icon | `custom_components/<domain>/brand/icon.png` |
| Description | First paragraph of `README.md` |
| Tested hardware | The quote starting `> **Tested with:**`, above the first `##` heading |
| Feature list | Bullets under `## Features` |

## Naming

- Repository: `ha-` plus the domain with dashes, for example `ha-lg-signage` for `lg_signage`
- Display name: brand, series, then the kind of device, for example "LG Signage Display"
- README title: `# <display name> for Home Assistant`
- README order: Features, Requirements, Installation, Setup, Entities, Actions, then the rest
- GitHub description: "Home Assistant integration for ..."

Never change the domain of a published integration. That breaks existing installs.

## Hiding a repository

Add its name to `exclude` in `config.json`.

## Previewing

```bash
python3 ha-integrations/build.py
```

Edit `template.html` or `style.css` for the layout. `index.html` and `icons/` are
generated.
