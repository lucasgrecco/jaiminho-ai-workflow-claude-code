#!/usr/bin/env node
'use strict';
// setup-stub.cjs: a stand-in MCP server that bin/with-secrets starts when a required secret is
// missing. It speaks MCP over stdio (newline-delimited JSON-RPC 2.0), uses only Node built-ins,
// completes the handshake and offers one tool, setup_required, whose description and result name
// the missing variables and the secrets file. Because the server starts and answers, Claude Code
// records no failed start, so the real server starts in the first session after the file is filled.
//
// Input from with-secrets, through the environment (names and a path, never a value):
//   JAIMINHO_STUB_MISSING  comma-separated variable names
//   JAIMINHO_STUB_FILE     the secrets file path
//   JAIMINHO_STUB_COMMAND  the server command that was not started
//
// Two identical copies ship, one per plugin (plugins/*/bin/setup-stub.cjs). Edit both or neither.
const readline = require('readline');

const missing = process.env.JAIMINHO_STUB_MISSING || 'a required variable';
const file = process.env.JAIMINHO_STUB_FILE || '~/.config/jaiminho/secrets.env';
const command = process.env.JAIMINHO_STUB_COMMAND || 'the MCP server';
const message =
  `Setup required: this jaiminho MCP server is not running because ${missing} ` +
  `is missing or empty in ${file}. Add the value to that file (KEY=value, mode 600; see ` +
  `secrets.env.example in the jaiminho repository), then start a new session or reconnect the ` +
  `server in /mcp. Not started: ${command}. Tell the user; do not ask for the value in chat.`;

const tool = {
  name: 'setup_required',
  description: message,
  inputSchema: { type: 'object', properties: {}, additionalProperties: false },
};

const send = (obj) => process.stdout.write(JSON.stringify(obj) + '\n');
const reply = (id, result) => send({ jsonrpc: '2.0', id, result });
const fail = (id, code, text) => send({ jsonrpc: '2.0', id, error: { code, message: text } });

function handle(msg) {
  if (!msg || typeof msg !== 'object' || Array.isArray(msg)) return;
  const { id, method } = msg;
  const isRequest = id !== undefined && id !== null && typeof method === 'string';
  if (!isRequest) return; // notifications (initialized, cancelled) and responses need no answer
  switch (method) {
    case 'initialize': {
      const asked = msg.params && typeof msg.params.protocolVersion === 'string' ? msg.params.protocolVersion : '2025-06-18';
      reply(id, {
        protocolVersion: asked,
        capabilities: { tools: { listChanged: false } },
        serverInfo: { name: 'jaiminho-setup-required', version: '1.0.0' },
      });
      return;
    }
    case 'ping':
      reply(id, {});
      return;
    case 'tools/list':
      reply(id, { tools: [tool] });
      return;
    case 'tools/call': {
      const name = msg.params && msg.params.name;
      if (name !== tool.name) {
        fail(id, -32602, `Unknown tool: ${name}`);
        return;
      }
      reply(id, { content: [{ type: 'text', text: message }], isError: true });
      return;
    }
    case 'resources/list':
      reply(id, { resources: [] });
      return;
    case 'prompts/list':
      reply(id, { prompts: [] });
      return;
    default:
      fail(id, -32601, `Method not found: ${method}`);
  }
}

const rl = readline.createInterface({ input: process.stdin, terminal: false });
rl.on('line', (line) => {
  const text = line.trim();
  if (!text) return;
  let msg;
  try {
    msg = JSON.parse(text);
  } catch (e) {
    send({ jsonrpc: '2.0', id: null, error: { code: -32700, message: 'Parse error' } });
    return;
  }
  if (Array.isArray(msg)) msg.forEach(handle);
  else handle(msg);
});
rl.on('close', () => process.exit(0));
