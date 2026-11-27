# User guide screenshots

This mini project uses Playwright to capture the actual React frontend with mocked API responses. It requires no backend, database, Ncore/TMDB account, email service, or client devices. All names, emails, tokens, downloads, and sessions are fixtures.

From the repository root:

```sh
make screenshots-install
make screenshots
make screenshots-check
```

Installation needs Node and pnpm (see `webapp/frontend/.nvmrc` and `package.json`) and downloads the pinned Playwright Chromium build. When nvm is available, targets select the frontend's Node version automatically. Chromium must have its operating system libraries installed. Dependencies and browser binaries stay under ignored `node_modules` directories.

`make screenshots` starts Vite on `127.0.0.1:4173`, opens each view, performs the relevant interactions, and writes all 14 PNGs directly to `doc/images/screenshots`. It stops its server when finished. Port 4173 must be free. The run preserves the previous guide's login, status, settings, devices, token-copy notification, device-settings dialog, download results, cropped device menu, TMDB results, and admin overview. It adds password, session, and wishlist views.

`make screenshots-check` runs the same scenarios without changing the images and compares them byte for byte. It also verifies password mismatch handling, the submitted password request, session removal after revocation, and download filtering. Every screenshot referenced by `doc/USAGE.md` must have a matching capture, and unexpected API or external requests fail the run. These checks exercise the frontend against fixtures; they do not test backend authentication or authorization.

The capture settings fix Chromium, viewport (1464 × 876 CSS pixels), scale (1×), dark mode, English, UTC, and the current date. Animations are disabled during capture and image/font loading is awaited. Screenshots contain only the visible browser viewport; the download device menu, password form, and session list are cropped from that visible area. Pixel comparison requires the same OS and fonts as the original capture, since font rendering can differ between platforms. Regenerate all images together when changing environments intentionally.

Edit `fixtures.mjs` to change example data and `guide.spec.mjs` to change interactions or add views. `playwright.config.mjs` controls rendering and Vite startup. The two poster images in `assets/` were cropped from the previous guide's TMDB screenshot so captures reuse its artwork without external requests. Playwright's [API mocking](https://playwright.dev/docs/mock), [clock](https://playwright.dev/docs/api/class-clock), and [web server](https://playwright.dev/docs/test-webserver) documentation describe the underlying APIs.

`make format` and `make lint` include this project's formatting and JavaScript syntax checks. On failure, traces and diagnostics are saved under the ignored `webapp/frontend/screenshots/test-results/` directory.
