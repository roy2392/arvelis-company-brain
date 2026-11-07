import { App } from '@modelcontextprotocol/ext-apps';
import { renderResult, showConnectionFailure } from './render.mjs';

const app = new App({ name: 'Company Brain evidence', version: '1.0.0' });
// Register before connecting so an immediate host notification cannot be lost.
app.ontoolresult = (result) => renderResult(result);
app.ontoolcancelled = () => showConnectionFailure('The tool call was cancelled. No completed evidence is available in this view.');
app.connect().catch(() => showConnectionFailure('The evidence view could not connect. Read the original tool result in the conversation.'));
// This app never invokes tools, opens links, requests permissions, or sends
// business evidence back to the host/model. It only receives this tool result.
