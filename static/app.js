// ~*~ RetroBot 97 / Nova 2030 - Sohbet istemcisi ~*~

const chatLog = document.getElementById("chat-log");
const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const sendButton = document.getElementById("send-button");
const statusBar = document.getElementById("status-bar");
const counter = document.getElementById("counter");
const eraToggle = document.getElementById("era-toggle");

// Her donemin arayuz metinleri
const ERAS = {
  "1997": {
    pageTitle: "~*~ RetroBot 97 ~*~ Siber Sohbet Odasi",
    toggleLabel: "⚡ MODERNLESTIR ⚡",
    botName: "<RetroBot97> ",
    userName: "<Sen> ",
    placeholder: "Mesajini buraya yaz ve GONDER'e bas...",
    sendLabel: "GONDER",
    ready: "Hazir. Baglanti: 56.6 Kbps",
    busy: "Araniyor... *biiip-krrrr-szzzz* Veri aliniyor...",
    typing: "RetroBot yaziyor...",
    connected: "*** RetroBot97 sohbet odasina baglandiniz ***",
    greeting: "Selam! Ben RetroBot 97. Modemim isindi, hazirim! Bana ne istersen sorabilirsin :-)",
    errorPrefix: "HATA: ",
    offline: "Baglanti koptu! Biri telefonu mu kaldirdi? ",
  },
  "2030": {
    pageTitle: "Nova · 2030",
    toggleLabel: "↺ 1997'ye don",
    botName: "Nova: ",
    userName: "Sen: ",
    placeholder: "Nova'ya bir sey sor...",
    sendLabel: "Gonder",
    ready: "Uctan uca sifreli · Gecikme 3 ms",
    busy: "Nova dusunuyor...",
    typing: "Nova yaziyor...",
    connected: "Yeni oturum baslatildi",
    greeting: "Merhaba! Ben Nova. Bugun sana nasil yardimci olabilirim?",
    errorPrefix: "",
    offline: "Baglanti kurulamadi. ",
  },
};

let era = "1997";
let history = []; // Sunucuya her istekte gonderilen sohbet gecmisi
let busy = false;

function t() {
  return ERAS[era];
}

function addMessage(role, text) {
  const div = document.createElement("div");
  div.className = "msg " + role;

  if (role === "user" || role === "bot") {
    const name = document.createElement("span");
    name.className = "name";
    name.textContent = role === "user" ? t().userName : t().botName;
    div.appendChild(name);
  }

  // textContent kullaniyoruz ki mesajdaki HTML calismasin
  div.appendChild(document.createTextNode(text));
  chatLog.appendChild(div);
  chatLog.scrollTop = chatLog.scrollHeight;
  return div;
}

function setBusy(value) {
  busy = value;
  sendButton.disabled = value;
  chatInput.disabled = value;
  eraToggle.disabled = value;
  statusBar.textContent = value ? t().busy : t().ready;
}

// Sohbeti temizleyip secilen donemin karsilamasiyla yeniden baslatir
function startConversation() {
  history = [];
  chatLog.innerHTML = "";
  addMessage("system", t().connected);
  addMessage("bot", t().greeting);
}

function applyEra(newEra, animate) {
  era = newEra;
  document.body.classList.toggle("modern", era === "2030");
  document.title = t().pageTitle;
  eraToggle.textContent = t().toggleLabel;
  chatInput.placeholder = t().placeholder;
  sendButton.textContent = t().sendLabel;
  statusBar.textContent = t().ready;
  startConversation();

  if (animate) {
    document.body.classList.remove("era-switching");
    void document.body.offsetWidth; // animasyonu yeniden tetiklemek icin
    document.body.classList.add("era-switching");
  }

  try {
    localStorage.setItem("retrobot_era", era);
  } catch (e) {
    // localStorage kullanilamiyorsa secim sadece bu oturumda kalir
  }
  chatInput.focus();
}

async function sendMessage(text) {
  const sentEra = era;
  addMessage("user", text);
  setBusy(true);
  const waiting = addMessage("system", t().typing);

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, history: history, era: sentEra }),
    });
    const data = await response.json();
    waiting.remove();

    if (!response.ok) {
      addMessage("error", t().errorPrefix + (data.detail || "Bilinmeyen bir sorun olustu."));
      return;
    }

    addMessage("bot", data.reply);
    history.push({ role: "user", text: text });
    history.push({ role: "bot", text: data.reply });
  } catch (err) {
    waiting.remove();
    addMessage("error", t().offline + "(" + err.message + ")");
  } finally {
    setBusy(false);
    chatInput.focus();
  }
}

chatForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = chatInput.value.trim();
  if (!text || busy) return;
  chatInput.value = "";
  sendMessage(text);
});

eraToggle.addEventListener("click", () => {
  if (busy) return;
  applyEra(era === "1997" ? "2030" : "1997", true);
});

// Sahte ziyaretci sayaci: her ziyarette biraz artar
function updateCounter() {
  let visits = 1337;
  try {
    visits = parseInt(localStorage.getItem("retrobot_visits") || "1337", 10) + 1;
    localStorage.setItem("retrobot_visits", String(visits));
  } catch (e) {
    // localStorage kullanilamiyorsa varsayilan deger kalir
  }
  counter.textContent = String(visits).padStart(6, "0");
}

updateCounter();

let savedEra = "1997";
try {
  savedEra = localStorage.getItem("retrobot_era") === "2030" ? "2030" : "1997";
} catch (e) {
  // varsayilan 1997
}
applyEra(savedEra, false);
