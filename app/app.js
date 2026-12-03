import { createClient } from "https://esm.sh/genlayer-js";
import { studionet } from "https://esm.sh/genlayer-js/chains";

// ---- Config ------------------------------------------------------------
const CONTRACT_ADDRESS = "0x32ebF1b76033F564B3cD911f998dAf306560E627";
const GITHUB_URL = "https://github.com/fulede9394/genlayer-paraclaim";
const EXPLORER_URL = "https://explorer-studio.genlayer.com/address/" + CONTRACT_ADDRESS;
const WEI = 10n ** 18n;

// ---- DOM ---------------------------------------------------------------
const $ = (id) => document.getElementById(id);
const statusLine = $("status-line");

function setStatus(msg, isError = false) {
  statusLine.textContent = msg || "";
  statusLine.classList.toggle("error", !!isError);
}

// ---- Value helpers -----------------------------------------------------
function weiToGen(wei) {
  let w;
  try { w = BigInt(wei); } catch { return String(wei); }
  const whole = w / WEI;
  const frac = (w % WEI).toString().padStart(18, "0").replace(/0+$/, "");
  return frac ? `${whole}.${frac}` : `${whole}`;
}
function genToWei(text) {
  const [whole, frac = ""] = String(text).trim().split(".");
  const fracPadded = (frac + "000000000000000000").slice(0, 18);
  return BigInt(whole || "0") * WEI + BigInt(fracPadded || "0");
}
function norm(v) {
  if (typeof v === "string") {
    const t = v.trim();
    if ((t.startsWith("{") && t.endsWith("}")) || (t.startsWith("[") && t.endsWith("]"))) {
      try { return norm(JSON.parse(t)); } catch { return v; }
    }
    return v;
  }
  if (typeof v === "bigint") return v.toString();
  if (Array.isArray(v)) return v.map(norm);
  if (v && typeof v === "object") {
    const out = {};
    for (const k of Object.keys(v)) out[k] = norm(v[k]);
    return out;
  }
  return v;
}
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

// ---- Clients -----------------------------------------------------------
const readClient = createClient({ chain: studionet });
let walletAddress = null;
let writeClient = null;

async function read(fn, args = []) {
  const res = await readClient.readContract({
    address: CONTRACT_ADDRESS,
    functionName: fn,
    args,
  });
  return norm(res);
}

async function connectWallet() {
  if (!window.ethereum) {
    setStatus("No wallet found. Install MetaMask, then reload this page.", true);
    return;
  }
  try {
    const accounts = await window.ethereum.request({ method: "eth_requestAccounts" });
    walletAddress = accounts[0];
    try {
      await window.ethereum.request({
        method: "wallet_switchEthereumChain",
        params: [{ chainId: "0xF237" }], // 61999 StudioNet
      });
    } catch (switchErr) {
      if (switchErr && switchErr.code === 4902) {
        await window.ethereum.request({
          method: "wallet_addEthereumChain",
          params: [{
            chainId: "0xF237",
            chainName: "GenLayer StudioNet",
            rpcUrls: ["https://studio.genlayer.com/api"],
            nativeCurrency: { name: "GEN", symbol: "GEN", decimals: 18 },
            blockExplorerUrls: ["https://explorer-studio.genlayer.com"],
          }],
        });
      }
    }
    writeClient = createClient({
      chain: studionet,
      account: walletAddress,
      provider: window.ethereum,
    });
    $("wallet-label").textContent =
      walletAddress.slice(0, 6) + "…" + walletAddress.slice(-4);
    $("connect-btn").textContent = "Connected";
    setStatus("Wallet connected on StudioNet.");
  } catch (e) {
    setStatus("Wallet connection failed: " + (e.message || e), true);
  }
}

async function write(fn, args, valueWei, busyBtn) {
  if (!writeClient) {
    setStatus("Connect your wallet first — writes need a signature.", true);
    return null;
  }
  if (busyBtn) busyBtn.disabled = true;
  try {
    setStatus(`Sending ${fn}… confirm it in your wallet.`);
    const hash = await writeClient.writeContract({
      address: CONTRACT_ADDRESS,
      functionName: fn,
      args,
      value: valueWei ?? 0n,
    });
    setStatus(`Transaction ${String(hash).slice(0, 14)}… submitted — waiting for acceptance.`);
    await writeClient.waitForTransactionReceipt({ hash, status: "ACCEPTED" });
    setStatus(`Transaction accepted. Consensus and finalization continue in the background.`);
    return hash;
  } catch (e) {
    setStatus(`${fn} failed: ` + (e.message || e), true);
    return null;
  } finally {
    if (busyBtn) busyBtn.disabled = false;
  }
}

// ---- Rendering ---------------------------------------------------------
async function refresh() {
  try {
    const [pool, reserved, pCount, cCount] = await Promise.all([
      read("get_pool_balance"),
      read("get_reserved_gen"),
      read("get_policy_count"),
      read("get_claim_count"),
    ]);
    $("stat-pool").textContent = weiToGen(pool);
    $("stat-reserved").textContent = String(reserved);
    $("stat-policies").textContent = String(pCount);
    $("stat-claims").textContent = String(cCount);
    $("stat-contract").textContent =
      CONTRACT_ADDRESS.slice(0, 8) + "…" + CONTRACT_ADDRESS.slice(-6);

    const policies = [];
    for (let i = 0; i < Number(pCount); i++) policies.push(await read("get_policy", [i]));
    $("policies").innerHTML = policies.length
      ? policies.map(policyCard).join("")
      : `<p class="muted">No policies yet. Buy the first one above.</p>`;

    const claims = [];
    for (let i = 0; i < Number(cCount); i++) claims.push(await read("get_claim", [i]));
    $("claims").innerHTML = claims.length
      ? claims.map(claimCard).join("")
      : `<p class="muted">No claims yet. File one from a policy.</p>`;

    document.querySelectorAll("[data-file-claim]").forEach((b) =>
      b.addEventListener("click", () => onFileClaim(Number(b.dataset.fileClaim), b)));
    document.querySelectorAll("[data-resolve-claim]").forEach((b) =>
      b.addEventListener("click", () => onResolveClaim(Number(b.dataset.resolveClaim), b)));
  } catch (e) {
    setStatus("Could not read the contract: " + (e.message || e), true);
  }
}

function policyCard(p) {
  return `<div class="item">
    <div class="item-head"><span class="item-title">${esc(p.location_name)}</span>
      <span class="badge PENDING">Policy #${esc(p.id)}</span></div>
    <dl>
      <dt>Hazard</dt><dd>${esc(p.hazard)} ≥ ${esc(p.threshold)}</dd>
      <dt>Window</dt><dd>${esc(p.start_date)} → ${esc(p.end_date)}</dd>
      <dt>Location</dt><dd>${esc(p.latitude)}, ${esc(p.longitude)}</dd>
      <dt>Payout</dt><dd>${esc(p.payout_gen)} GEN</dd>
      <dt>Holder</dt><dd class="mono">${esc(p.holder)}</dd>
    </dl>
    <button class="btn btn-small" data-file-claim="${esc(p.id)}">File a claim</button>
  </div>`;
}

function claimCard(c) {
  const resolveBtn = c.status === "PENDING"
    ? `<button class="btn btn-small btn-primary" data-resolve-claim="${esc(c.id)}">Resolve claim</button>`
    : "";
  const evidence = c.evidence
    ? `<div class="evidence"><strong>Evidence:</strong> ${esc(c.evidence)}</div>`
    : "";
  const payout = c.status !== "PENDING"
    ? `<dt>Paid out</dt><dd>${weiToGen(c.payout_wei)} GEN</dd>`
    : "";
  return `<div class="item">
    <div class="item-head"><span class="item-title">Claim #${esc(c.id)}</span>
      <span class="badge ${esc(c.status)}">${esc(c.status)}</span></div>
    <dl>
      <dt>Policy</dt><dd>#${esc(c.policy_id)}</dd>
      ${payout}
    </dl>
    ${evidence}
    ${resolveBtn}
  </div>`;
}

// ---- Actions -----------------------------------------------------------
async function onFund() {
  const amount = $("fund-amount").value;
  if (!amount || Number(amount) <= 0) { setStatus("Enter an amount of GEN to fund.", true); return; }
  const hash = await write("fund_pool", [], genToWei(amount), $("fund-btn"));
  if (hash) { setStatus("Pool funded."); await refresh(); }
}

function updatePremium() {
  const payout = Number($("p-payout").value || 0);
  $("p-premium").value = payout > 0 ? `${payout / 10} GEN` : "";
}

async function onBuy() {
  const name = $("p-name").value.trim();
  const lat = $("p-lat").value.trim();
  const lon = $("p-lon").value.trim();
  const hazard = $("p-hazard").value;
  const threshold = Number($("p-threshold").value);
  const payout = Number($("p-payout").value);
  const start = $("p-start").value;
  const end = $("p-end").value;
  if (!name || !lat || !lon || !threshold || !payout || !start || !end) {
    setStatus("Fill in every policy field first.", true);
    return;
  }
  const premiumWei = genToWei(String(payout)) / 10n;
  const hash = await write(
    "create_policy",
    [name, lat, lon, hazard, threshold, payout, start, end],
    premiumWei,
    $("buy-btn"),
  );
  if (hash) { setStatus("Policy bought. It appears in the list below."); await refresh(); }
}

async function onFileClaim(policyId, btn) {
  const hash = await write("file_claim", [policyId], 0n, btn);
  if (hash) { setStatus(`Claim filed on policy #${policyId}.`); await refresh(); }
}

async function onResolveClaim(claimId, btn) {
  const hash = await write("resolve_claim", [claimId], 0n, btn);
  if (!hash) return;
  setStatus(`Resolving claim #${claimId} — validators are fetching both datasets…`);
  const deadline = Date.now() + 8 * 60 * 1000;
  while (Date.now() < deadline) {
    await new Promise((r) => setTimeout(r, 15000));
    try {
      const status = await read("get_claim_status", [claimId]);
      if (status !== "PENDING") {
        setStatus(`Claim #${claimId} resolved: ${status}.`);
        await refresh();
        return;
      }
    } catch { /* keep polling */ }
  }
  setStatus(`Claim #${claimId} is still finalizing — refresh in a bit to see the verdict.`);
  await refresh();
}

// ---- Wire up -----------------------------------------------------------
$("connect-btn").addEventListener("click", connectWallet);
$("fund-btn").addEventListener("click", onFund);
$("buy-btn").addEventListener("click", onBuy);
$("refresh-btn").addEventListener("click", refresh);
$("p-payout").addEventListener("input", updatePremium);
$("github-link").href = GITHUB_URL;
$("explorer-link").href = EXPLORER_URL;
updatePremium();
refresh();
