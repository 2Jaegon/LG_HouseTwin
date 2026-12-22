// File 객체를 브라우저에 저장해 첫 화면을 다시 열어도 같은 파일로 시작한다.
let database;

function openDatabase() {
  database ??= new Promise((resolve, reject) => {
    const request = indexedDB.open("housetwin-upload", 1);
    request.onupgradeneeded = () => request.result.createObjectStore("drafts");
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  }).catch((error) => {
    database = null;
    throw error;
  });
  return database;
}

async function draftTransaction(mode, action) {
  const db = await openDatabase();
  return new Promise((resolve, reject) => {
    const tx = db.transaction("drafts", mode);
    const request = action(tx.objectStore("drafts"));
    tx.oncomplete = () => resolve(request.result);
    tx.onabort = () => reject(tx.error);
    if (mode === "readwrite") tx.commit?.();
  });
}

export function readUploadDraft() {
  return draftTransaction("readonly", (store) => store.get("start"));
}

export function writeUploadDraft(draft) {
  return draftTransaction("readwrite", (store) => draft ? store.put(draft, "start") : store.delete("start"));
}
