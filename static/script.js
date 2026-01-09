const recordBtn = document.getElementById("record-btn");
const translateBtn = document.getElementById("translate-btn");
const playBtn = document.getElementById("play-audio");
const inputText = document.getElementById("input-text");
const outputText = document.getElementById("output-text");
const statusEl = document.getElementById("status");

let mediaRecorder;
let audioChunks = [];
let audioBase64 = null;

// 🎤 Start Recording
recordBtn.addEventListener("click", async () => {
    if (!navigator.mediaDevices.getUserMedia) {
        alert("Microphone not supported in this browser.");
        return;
    }
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    mediaRecorder = new MediaRecorder(stream);
    audioChunks = [];

    mediaRecorder.ondataavailable = e => {
        if (e.data.size > 0) audioChunks.push(e.data);
    };

    mediaRecorder.onstop = async () => {
        const blob = new Blob(audioChunks, { type: "audio/webm" });
        const formData = new FormData();
        formData.append("audio", blob, "speech.webm");
        formData.append("lang", document.getElementById("source-lang").value + "-IN");

        statusEl.innerText = "Processing speech...";
        const res = await fetch("/speech-to-text", { method: "POST", body: formData });
        const data = await res.json();
        statusEl.innerText = "";

        if (data.text) {
            inputText.value = data.text;
        } else {
            alert(data.error || "Error converting speech to text");
        }
    };

    mediaRecorder.start();
    setTimeout(() => mediaRecorder.stop(), 4000); // record 4s
});

// 🔄 Translate
translateBtn.addEventListener("click", async () => {
    const text = inputText.value.trim();
    if (!text) return;

    const sourceLang = document.getElementById("source-lang").value;
    const targetLang = document.getElementById("target-lang").value;

    statusEl.innerText = "Translating...";
    const res = await fetch("/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, source_lang: sourceLang, target_lang: targetLang })
    });
    const data = await res.json();
    statusEl.innerText = "";

    if (data.translated_text) {
        outputText.innerText = data.translated_text;
        if (data.audio) {
            audioBase64 = data.audio;
            playBtn.disabled = false;
        }
    } else {
        alert(data.error || "Translation failed");
    }
});

// 🔊 Play TTS
playBtn.addEventListener("click", () => {
    if (!audioBase64) return;
    const audio = new Audio("data:audio/mp3;base64," + audioBase64);
    audio.play();
});
