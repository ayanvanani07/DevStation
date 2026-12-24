#!/usr/bin/env node
/**
 * Centralized version manifest verification & synchronization script.
 * Source of truth: root version.json
 *
 * Usage:
 *   node scripts/sync-version.js --check
 *   node scripts/sync-version.js --write
 */

const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const MANIFEST_PATH = path.join(ROOT, 'version.json');
const ROOT_PKG_PATH = path.join(ROOT, 'package.json');
const ROOT_LOCK_PATH = path.join(ROOT, 'package-lock.json');
const FRONTEND_PKG_PATH = path.join(ROOT, 'frontend', 'package.json');
const FRONTEND_LOCK_PATH = path.join(ROOT, 'frontend', 'package-lock.json');
const CONTRACT_SCHEMA_PATH = path.join(ROOT, 'shared', 'schemas', 'agent-contract.json');
const AGENT_CONFIG_PATH = path.join(ROOT, 'agent', 'config.py');
const AGENT_VERSION_FALLBACK_PATH = path.join(ROOT, 'agent', 'version.json');

function readJson(filePath) {
  return JSON.parse(fs.readFileSync(filePath, 'utf8'));
}

function main() {
  const args = new Set(process.argv.slice(2));
  const shouldWrite = args.has('--write');

  if (!fs.existsSync(MANIFEST_PATH)) {
    console.error(`Missing root manifest: ${MANIFEST_PATH}`);
    process.exit(1);
  }

  const manifest = readJson(MANIFEST_PATH);
  const targetVersion = String(manifest.version || '').trim();
  const targetSchema = String(manifest.schemaVersion || '').trim();
  const targetApiVersion = String(manifest.apiVersion || '').trim();

  if (!targetVersion || !targetSchema || !targetApiVersion) {
    console.error('version.json must define version, apiVersion, and schemaVersion.');
    process.exit(1);
  }

  const mismatches = [];

  // 1. Check / sync root package.json
  const rootPkg = readJson(ROOT_PKG_PATH);
  if (rootPkg.version !== targetVersion) {
    if (shouldWrite) {
      rootPkg.version = targetVersion;
      fs.writeFileSync(ROOT_PKG_PATH, `${JSON.stringify(rootPkg, null, 2)}\n`, 'utf8');
    } else {
      mismatches.push(`package.json version (${rootPkg.version} !== ${targetVersion})`);
    }
  }

  // 2. Check / sync frontend/package.json
  const frontendPkg = readJson(FRONTEND_PKG_PATH);
  if (frontendPkg.version !== targetVersion) {
    if (shouldWrite) {
      frontendPkg.version = targetVersion;
      fs.writeFileSync(FRONTEND_PKG_PATH, `${JSON.stringify(frontendPkg, null, 2)}\n`, 'utf8');
    } else {
      mismatches.push(`frontend/package.json version (${frontendPkg.version} !== ${targetVersion})`);
    }
  }

  // 3. Check / sync agent/config.py fallback constants
  let agentConfig = fs.readFileSync(AGENT_CONFIG_PATH, 'utf8');
  const appVerMatch = agentConfig.match(/app_version:\s*str\s*=\s*_MANIFEST\.get\([^)]*"([^"]+)"\)|app_version:\s*str\s*=\s*"([^"]+)"/);
  const schemaMatch = agentConfig.match(/schema_version:\s*str\s*=\s*_MANIFEST\.get\([^)]*"([^"]+)"\)|schema_version:\s*str\s*=\s*"([^"]+)"/);
  const currentAgentVer = appVerMatch ? (appVerMatch[1] || appVerMatch[2]) : null;
  const currentSchemaVer = schemaMatch ? (schemaMatch[1] || schemaMatch[2]) : null;

  if (currentAgentVer !== targetVersion) {
    if (shouldWrite) {
      agentConfig = agentConfig.replace(
        /(app_version:\s*str\s*=\s*(?:_MANIFEST\.get\([^,]+,\s*)?")([^"]+)("\)?)/,
        `$1${targetVersion}$3`
      );
      fs.writeFileSync(AGENT_CONFIG_PATH, agentConfig, 'utf8');
    } else {
      mismatches.push(`agent/config.py app_version (${currentAgentVer} !== ${targetVersion})`);
    }
  }

  if (currentSchemaVer !== targetSchema) {
    if (shouldWrite) {
      agentConfig = fs.readFileSync(AGENT_CONFIG_PATH, 'utf8').replace(
        /(schema_version:\s*str\s*=\s*(?:_MANIFEST\.get\([^,]+,\s*)?")([^"]+)("\)?)/,
        `$1${targetSchema}$3`
      );
      fs.writeFileSync(AGENT_CONFIG_PATH, agentConfig, 'utf8');
    } else {
      mismatches.push(`agent/config.py schema_version (${currentSchemaVer} !== ${targetSchema})`);
    }
  }

  // 4. Mirror manifest cleanly into agent/version.json for standalone PyInstaller packaging
  const manifestFormatted = `${JSON.stringify(manifest, null, 2)}\n`;
  let agentManifestMatches = false;
  if (fs.existsSync(AGENT_VERSION_FALLBACK_PATH)) {
    try {
      agentManifestMatches =
        JSON.stringify(readJson(AGENT_VERSION_FALLBACK_PATH)) === JSON.stringify(manifest);
    } catch {
      agentManifestMatches = false;
    }
  }
  if (!agentManifestMatches) {
    if (shouldWrite) {
      fs.writeFileSync(AGENT_VERSION_FALLBACK_PATH, manifestFormatted, 'utf8');
    } else {
      mismatches.push('agent/version.json is missing or out of sync with root version.json');
    }
  }

  // 5. Check / sync lockfile root versions & shared contract schema
  for (const [label, lockPath] of [
    ['package-lock.json', ROOT_LOCK_PATH],
    ['frontend/package-lock.json', FRONTEND_LOCK_PATH],
  ]) {
    if (!fs.existsSync(lockPath)) continue;
    const lockJson = readJson(lockPath);
    const topMismatch = lockJson.version !== targetVersion;
    const rootPkgMismatch = lockJson.packages && lockJson.packages[''] && lockJson.packages[''].version !== targetVersion;
    if (topMismatch || rootPkgMismatch) {
      if (shouldWrite) {
        lockJson.version = targetVersion;
        if (lockJson.packages && lockJson.packages['']) {
          lockJson.packages[''].version = targetVersion;
        }
        fs.writeFileSync(lockPath, `${JSON.stringify(lockJson, null, 2)}\n`, 'utf8');
      } else {
        mismatches.push(`${label} version (${lockJson.version} !== ${targetVersion})`);
      }
    }
  }

  if (fs.existsSync(CONTRACT_SCHEMA_PATH)) {
    const contractJson = readJson(CONTRACT_SCHEMA_PATH);
    if (contractJson.version !== targetVersion) {
      if (shouldWrite) {
        contractJson.version = targetVersion;
        fs.writeFileSync(CONTRACT_SCHEMA_PATH, `${JSON.stringify(contractJson, null, 2)}\n`, 'utf8');
      } else {
        mismatches.push(`shared/schemas/agent-contract.json version (${contractJson.version} !== ${targetVersion})`);
      }
    }
  }

  if (mismatches.length > 0) {
    console.error('Version alignment check FAILED:');
    for (const item of mismatches) {
      console.error(`  - ${item}`);
    }
    console.error('Run `node scripts/sync-version.js --write` to synchronize manifests.');
    process.exit(1);
  }

  console.log(
    `Version alignment verified: v${targetVersion} (API ${targetApiVersion}, Schema ${targetSchema}).`
  );
}

main();
