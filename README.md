# Limerick Bus Map

An interactive map to help people in greater Limerick estimate the walk to a city bus stop. The current prototype shows validated city routes and stops with route selection, stop search and boarding information. The walking layer shows network-based estimates across greater Limerick.

- [Product requirements](docs/requirements.md)
- [Roadmap](docs/roadmap.md)
- [Data sources and attribution](docs/data_sources.md)
- [First GTFS exploration](docs/gtfs_exploration.md)
- [Working decisions](docs/decisions.md)
- [Ubuntu setup, refresh and rebuild](docs/pipeline.md)
- [Accessibility method and quality review](docs/accessibility.md)

## Review the routes-and-stops map

Use [the GitHub Pages review URL](https://eoc7.github.io/bus-map/) once Pages has deployed. Changes to `website/` on `feature/limerick-city-bus-map` trigger a deployment to this same URL. Check [GitHub Actions](https://github.com/eoc7/bus-map/actions/workflows/pages.yml) for deployment status.

Tap **Walking access** to show estimated walking bands for the whole city bus network. You can also [open the walking layer directly](https://eoc7.github.io/bus-map/?walking=1). Open **Map key** above the map for the colour bands and stop symbols. **Expand** fills the browser window, and **Fit** recentres the map around the routes and stops currently shown. Select a route to isolate it and see scheduled headsigns. Use **Stops** to search the current selection by name or stop ID. Stop details show every qualifying route at that stop and whether it allows boarding in the observation window. The site serves its own scripts, styles, Leaflet 1.9.4 and map data. It loads OpenStreetMap tiles on demand.

Repository setup requires **Settings → Pages → Build and deployment → Source → GitHub Actions**. If the `github-pages` environment restricts deployment branches, allow `feature/limerick-city-bus-map` in its deployment branch policy. [GitHub Pages publishing settings](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) · [GitHub Pages and site visibility](https://docs.github.com/en/pages/getting-started-with-github-pages/about-github-pages)

## Run locally

Run these commands from the repository root on Ubuntu 24.04.

```bash
sudo apt update
sudo apt install git make python3 python3-venv osmium-tool
make setup
make download
make rebuild
make validate
make preview
```

Open [localhost:3000](http://localhost:3000/) for the static map. With a fresh checkout, `make preview` can serve the checked-in site before you download any data. See the [pipeline guide](docs/pipeline.md) for snapshot selection, parameter changes, quality review and the website data export.
