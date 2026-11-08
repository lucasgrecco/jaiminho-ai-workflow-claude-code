#!/usr/bin/env node
'use strict';
// Starts @timbreeding/jira-mcp-server 1.0.1 with its configuration taken from environment variables.
//
// Why this launcher exists (read from the package source, version 1.0.1):
// - build/jira/config/validation.js reads the base URL, username and API token only from
//   command-line arguments (--jira-base-url=, --jira-username=, --jira-api-token=). The entry point
//   does not read JIRA_* environment variables.
// - Arguments are visible to every local user in the process list (/proc/<pid>/cmdline).
// - build/index.js writes JSON.stringify(process.argv) to stderr on every start, and also to the
//   file named by LOG_FILE_PATH when that variable is set.
//
// This launcher runs as `node jira-launch.cjs` (no secret in the OS process arguments), builds the
// package's argument list in memory, removes LOG_FILE_PATH and DEBUG, and redacts the token from
// everything the server writes to stderr. Start it through bin/with-secrets and
// `npx --package=@timbreeding/jira-mcp-server@1.0.1`, which puts the package's bin on PATH.
const fs = require('fs');
const path = require('path');

const required = ['JIRA_BASE_URL', 'JIRA_USERNAME', 'JIRA_API_TOKEN'];
const missing = required.filter((k) => !process.env[k]);
if (missing.length) {
  process.stderr.write(`jaiminho-jira: missing ${missing.join(', ')}; start this server through bin/with-secrets\n`);
  process.exit(78);
}

let entry = null;
for (const dir of (process.env.PATH || '').split(path.delimiter)) {
  const candidate = path.join(dir, 'jira-mcp-server');
  try {
    if (dir && fs.existsSync(candidate)) { entry = fs.realpathSync(candidate); break; }
  } catch (e) { /* keep looking */ }
}
if (!entry) {
  process.stderr.write('jaiminho-jira: jira-mcp-server not found on PATH; start through npx --package=@timbreeding/jira-mcp-server@1.0.1\n');
  process.exit(127);
}

const baseUrl = process.env.JIRA_BASE_URL;
const username = process.env.JIRA_USERNAME;
const token = process.env.JIRA_API_TOKEN;
delete process.env.LOG_FILE_PATH;
delete process.env.DEBUG;

const hidden = [token, Buffer.from(`${username}:${token}`).toString('base64')].filter((s) => s && s.length >= 4);
const redact = (text) => hidden.reduce((acc, s) => acc.split(s).join('***'), text);
const originalWrite = process.stderr.write.bind(process.stderr);
process.stderr.write = function write(chunk, encoding, callback) {
  if (typeof encoding === 'function') { callback = encoding; encoding = undefined; }
  const text = typeof chunk === 'string'
    ? chunk
    : Buffer.from(chunk).toString(typeof encoding === 'string' && encoding !== 'buffer' ? encoding : 'utf8');
  return originalWrite(redact(text), callback);
};

process.argv = [
  process.argv[0],
  entry,
  `--jira-base-url=${baseUrl}`,
  `--jira-username=${username}`,
  `--jira-api-token=${token}`,
];
require(entry);
