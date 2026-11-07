# Company Brain evidence view

This MCP App displays the existing `get_query_result` response. CSV source
fields and values use text nodes and retain their original labels. No model
generates the table or derives closure dates, inactivity, current impact, or
release conclusions. Returned explanation text remains separately labeled and
requires review; the view does not control Claude's accompanying prose.
Literal rendering does not validate the source data or make generated
explanations authoritative.

The host delivers the owner-bound tool result through the official MCP Apps
bridge. The app invokes no tools, fetches no URLs, opens no links and requests no
permissions. All scripts and styles are bundled inline. The resource declares
no external CSP domains. Other MCP clients retain the original text response.

Successful result responses also copy their typed embedded-resource blocks into
`_meta["company-brain/evidence-v1"]` with `version: 1` and a `resources` array.
This response-only copy preserves filenames, MIME types and source bytes when a
host flattens the original content array. Existing metadata keys, content,
structured data and stored jobs are not rewritten; a reserved-key collision is
left intact. The view prefers original resource blocks, otherwise accepts only
a valid typed envelope. Plain text is never guessed to be a source attachment.
Exact attachment-text duplicates are omitted from the explanation section;
all other returned text stays verbatim. This transport copy does not certify
the data or its provenance.

The static resource receives only a deployment-level demo-profile boolean.
Neutral deployments do not assert that their data is simulated. Business
records and credentials are never embedded in the HTML asset.

Build with Node 20 or later from this directory:

```sh
npm ci --ignore-scripts --no-audit --no-fund
npm test
npm run build
npm run check
```

`package-lock.json` pins the SDK and bundler dependency tree. Commit the generated
`evidence.html` and `third-party-licenses.txt`; the Python container serves those
files without installing Node. `npm run check` rejects a bundle or license file
that differs from the locked source build.
The build removes SDK console calls without removing argument side effects and
rejects a generated script that still contains a console call. Full bundled
dependency licenses are retained in `third-party-licenses.txt`; installed
`node_modules` are excluded from the curated implementation package and image.

Only the first 20 returned rows of each CSV receive table previews, explicitly
labeled when more rows exist. The complete returned CSV text is separately
available up to the one-MiB per-attachment view bound. Larger or malformed inputs show a clear
fallback notice and remain in the unchanged original tool response.

Local browser checks with a mock host cover the SDK handshake, literal field
display and absence of logged evidence or unexpected host requests. In the
revision 16 Claude pilot, four initial cards failed to display; retrying the
final card loaded the view but supplied CSV text without typed attachment
cards. Historical saved backend output contains embedded CSV resources; the
revision-16 job's original shape remains unverified because its read-only blob
check failed. That historical result is unchanged.

Revision 17's fresh native Claude Desktop rehearsal displayed a completed view
with two CSV attachments and 40 exact visible preview/header labels. Checked
values matched fresh landed source projections, including 11 contract fields
and nine account attributes. No native host Retry, artifact Refresh or corrective
prompt was used. Capture clipped text nodes at 500 characters, so this does not
establish every CSV cell's fidelity. A separate Edge readback of the saved chat
still showed two host errors after one Retry, with no new query. The native pass
does not establish universal host support, model accuracy or release readiness.
See the [bounded E2E record](../../../evidence/2026-11-07/cleanup-recovery-e2e/README.md).

References:

- [MCP Apps build guide](https://modelcontextprotocol.io/extensions/apps/build)
- [MCP Apps specification](https://github.com/modelcontextprotocol/ext-apps/blob/main/specification/2026-01-26/apps.mdx)
