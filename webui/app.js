// app.js

const API_BASE = "http://127.0.0.1:8000";

const outputEl = document.getElementById("output");

function logResult(obj) {
  outputEl.textContent = JSON.stringify(obj, null, 2);
}

async function postTask(path) {
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
    });
    const data = await res.json();
    logResult(data);
  } catch (err) {
    logResult({ error: err.message });
  }
}

async function getJson(path) {
  try {
    const res = await fetch(`${API_BASE}${path}`);
    const data = await res.json();
    logResult(data);
  } catch (err) {
    logResult({ error: err.message });
  }
}

// --- Hook up buttons ---

document.getElementById("btnFetchCriminals").onclick = () =>
  postTask("/tasks/fetch_criminals");

document.getElementById("btnLoadCriminalsMySQL").onclick = () =>
  postTask("/tasks/load_criminals_to_mysql");

document.getElementById("btnFetchGoodPeople").onclick = () =>
  postTask("/tasks/fetch_good_people");

document.getElementById("btnLoadGoodPeopleMySQL").onclick = () =>
  postTask("/tasks/load_good_people_to_mysql");

document.getElementById("btnSyncRedis").onclick = () =>
  postTask("/tasks/sync_redis");

document.getElementById("btnEsReindex").onclick = () =>
  postTask("/tasks/es_reindex_criminals");

// Screening: criminal by UID
document.getElementById("btnCheckCriminal").onclick = () => {
  const uid = document.getElementById("inputCriminalUid").value.trim();
  if (!uid) {
    logResult({ error: "Please enter UID" });
    return;
  }
  getJson(`/screen/criminal?uid=${encodeURIComponent(uid)}`);
};

// Screening: good person by external_id
document.getElementById("btnCheckGood").onclick = () => {
  const extId = document.getElementById("inputGoodExtId").value.trim();
  if (!extId) {
    logResult({ error: "Please enter external_id" });
    return;
  }
  getJson(`/screen/good_person?external_id=${encodeURIComponent(extId)}`);
};

// ES search
document.getElementById("btnEsSearch").onclick = () => {
  const name = document.getElementById("inputEsName").value.trim();
  const nat = document.getElementById("inputEsNat").value.trim();
  if (!name) {
    logResult({ error: "Please enter a name query" });
    return;
  }
  const params = new URLSearchParams();
  params.set("name", name);
  if (nat) params.set("nationality", nat);

  getJson(`/search/es_criminals?${params.toString()}`);
};

// MySQL FULLTEXT search
document.getElementById("btnFtSearch").onclick = () => {
  const q = document.getElementById("inputFtQuery").value.trim();
  const mode = document.getElementById("selectFtMode").value;
  if (!q) {
    logResult({ error: "Please enter a FULLTEXT query" });
    return;
  }
  const params = new URLSearchParams();
  params.set("query", q);
  params.set("mode", mode);

  getJson(`/search/mysql_fulltext?${params.toString()}`);
};
