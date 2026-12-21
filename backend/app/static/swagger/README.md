# Swagger UI assets

`swagger-ui-bundle.js` and `swagger-ui.css` are distributed files from the npm
package `swagger-ui-dist@5.36.0`, bundled so `/docs` works without a CDN.
Upstream licenses are included alongside them.

Source: https://www.npmjs.com/package/swagger-ui-dist/v/5.36.0

To update, download the package with `npm pack swagger-ui-dist@<version>` in a
temporary directory, copy the JS/CSS files and their licenses, update this version
record, and run the API-docs backend/browser tests. Source maps and the alternative
standalone UI are intentionally omitted.
