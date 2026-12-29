(() => {
  "use strict";

  // ---------- Page elements ----------
  const app = document.getElementById("app");
  const form = document.getElementById("chat-form");
  const questionInput = document.getElementById("question");
  const askBtn = document.getElementById("ask-btn");
  const askLabel = document.getElementById("ask-label");
  const newChatBtn = document.getElementById("new-chat-btn");
  const formError = document.getElementById("form-error");
  const askedQuestion = document.getElementById("asked-question");
  const answerBox = document.getElementById("answer");
  const modelInfo = document.getElementById("model-info");
  const mascot = document.getElementById("mascot");
  const statusEl = document.getElementById("status");

  // ---------- Settings ----------
  const MAX_HISTORY = 20;       // how many earlier messages are sent as context
  const MAX_TEXT_LENGTH = 8000; // must match the limit in app/schemas.py
  const REDUCE_MOTION = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---------- State ----------
  let history = [];       // conversation memory (Gemini remembers nothing between requests)
  let busy = false;       // true while waiting for an answer
  let epoch = 0;          // increases on "New conversation" so late replies are ignored
  let revealTimer = null;
  let revealDone = null;  // lets "New conversation" end a running reveal
  let idleTimer = null;
  let lastAnswer = "";    // the latest answer; the Listen button reads this aloud

  // ---------- Mascot mood ----------
  // idle | thinking | happy | oops   (the CSS draws the face for each one)
  function setMood(mood) {
    app.dataset.state = mood;
  }

  function backToIdleAfter(ms) {
    clearTimeout(idleTimer);
    idleTimer = setTimeout(() => {
      if (!busy) setMood("idle");
    }, ms);
  }

  // ---------- Helpers ----------
  function showAnswer(text, style = "") {
    answerBox.textContent = text; // textContent is safe: it never runs HTML
    answerBox.className = "answer " + style;
  }

  function setBusy(isBusy) {
    busy = isBusy;
    askBtn.disabled = isBusy;
    askLabel.textContent = isBusy ? "Thinking" : "Ask";
  }

  function showFormError(text) {
    formError.textContent = text;
  }

  function readError(data) {
    if (data && typeof data.detail === "string") return data.detail;
    if (data && Array.isArray(data.detail)) return "Please check your question and try again.";
    return "Something went wrong. Please try again.";
  }

  // ---------- Formatting: turns Gemini's Markdown into clean, safe HTML ----------
  // Everything is built with createElement/textContent, so answer text can never run as HTML.

  function renderInline(text, parent) {
    const pattern = /(`[^`\n]+`)|(\*\*[^*\n]+?\*\*)|(\[[^\]\n]+\]\([^\s)]+\))|(\*[^*\s][^*\n]*?\*)/g;
    let last = 0;
    let match;
    while ((match = pattern.exec(text)) !== null) {
      if (match.index > last) parent.append(text.slice(last, match.index));
      const token = match[0];

      if (match[1]) {
        const code = document.createElement("code");
        code.textContent = token.slice(1, -1);
        parent.append(code);
      } else if (match[2]) {
        const strong = document.createElement("strong");
        renderInline(token.slice(2, -2), strong);
        parent.append(strong);
      } else if (match[3]) {
        const parts = token.match(/^\[([^\]]+)\]\(([^\s)]+)\)$/);
        let safeUrl = null;
        try {
          const url = new URL(parts[2]);
          if (url.protocol === "http:" || url.protocol === "https:") safeUrl = url.href;
        } catch (e) {
          safeUrl = null;
        }
        if (safeUrl) {
          const link = document.createElement("a");
          link.href = safeUrl;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          link.textContent = parts[1];
          parent.append(link);
        } else {
          parent.append(token); // unsafe or broken link: show it as plain text
        }
      } else {
        const em = document.createElement("em");
        renderInline(token.slice(1, -1), em);
        parent.append(em);
      }
      last = match.index + token.length;
    }
    if (last < text.length) parent.append(text.slice(last));
  }

  function renderMarkdown(source) {
    const fragment = document.createDocumentFragment();
    const lines = source.replace(/\r\n?/g, "\n").split("\n");
    const listPattern = /^(\s*)([-*•]|\d+[.)])\s+(.*)$/;
    let paragraph = [];
    let i = 0;

    function flushParagraph() {
      if (!paragraph.length) return;
      const p = document.createElement("p");
      paragraph.forEach((line, index) => {
        if (index) p.append(document.createElement("br"));
        renderInline(line, p);
      });
      fragment.append(p);
      paragraph = [];
    }

    while (i < lines.length) {
      const line = lines[i];

      // Code block
      if (/^\s*```/.test(line)) {
        flushParagraph();
        const buffer = [];
        i += 1;
        while (i < lines.length && !/^\s*```\s*$/.test(lines[i])) {
          buffer.push(lines[i]);
          i += 1;
        }
        i += 1;
        const pre = document.createElement("pre");
        const code = document.createElement("code");
        code.textContent = buffer.join("\n");
        pre.append(code);
        fragment.append(pre);
        continue;
      }

      // Blank line ends a paragraph
      if (!line.trim()) {
        flushParagraph();
        i += 1;
        continue;
      }

      // Heading
      const heading = line.match(/^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$/);
      if (heading) {
        flushParagraph();
        const h = document.createElement(heading[1].length <= 2 ? "h3" : "h4");
        h.className = "md-h";
        renderInline(heading[2], h);
        fragment.append(h);
        i += 1;
        continue;
      }

      // Horizontal rule
      if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) {
        flushParagraph();
        fragment.append(document.createElement("hr"));
        i += 1;
        continue;
      }

      // Quote
      if (/^\s*>/.test(line)) {
        flushParagraph();
        const quote = document.createElement("blockquote");
        const quoteLines = [];
        while (i < lines.length && /^\s*>/.test(lines[i])) {
          quoteLines.push(lines[i].replace(/^\s*>\s?/, ""));
          i += 1;
        }
        quoteLines.forEach((text, index) => {
          if (index) quote.append(document.createElement("br"));
          renderInline(text, quote);
        });
        fragment.append(quote);
        continue;
      }

      // Bulleted or numbered list (with one or more nesting levels)
      if (listPattern.test(line)) {
        flushParagraph();
        const stack = [];
        while (i < lines.length) {
          let current = lines[i];
          if (!current.trim()) {
            const next = lines.slice(i + 1).find((l) => l.trim());
            if (next && listPattern.test(next)) {
              i += 1;
              continue;
            }
            break;
          }
          const m = current.match(listPattern);
          if (!m) break;

          const indent = m[1].replace(/\t/g, "    ").length;
          const ordered = /\d/.test(m[2]);

          while (stack.length && indent < stack[stack.length - 1].indent) stack.pop();
          let top = stack[stack.length - 1];

          if (top && indent === top.indent && top.ordered !== ordered) {
            stack.pop();
            top = stack[stack.length - 1];
          }
          if (!top || indent > top.indent || stack.length === 0 || stack[stack.length - 1].indent !== indent) {
            const list = document.createElement(ordered ? "ol" : "ul");
            if (ordered && parseInt(m[2], 10) > 1) list.start = parseInt(m[2], 10);
            if (top) {
              const parentItem = top.el.lastElementChild || top.el;
              parentItem.append(list);
            } else {
              fragment.append(list);
            }
            stack.push({ indent, el: list, ordered });
            top = stack[stack.length - 1];
          }

          const item = document.createElement("li");
          renderInline(m[3], item);
          top.el.append(item);
          i += 1;
        }
        continue;
      }

      paragraph.push(line.trim());
      i += 1;
    }
    flushParagraph();
    return fragment;
  }

  // Shows the formatted answer; each block fades in one after another (about 1.3 seconds at most)
  function showFormattedAnswer(text) {
    return new Promise((resolve) => {
      answerBox.className = "answer md";
      answerBox.replaceChildren(renderMarkdown(text));

      const blocks = Array.from(answerBox.children);
      const gap = Math.min(90, Math.floor(1000 / Math.max(blocks.length, 1)));
      blocks.forEach((block, index) => {
        block.classList.add("rv");
        block.style.setProperty("--d", index * gap + "ms");
      });

      const finish = () => {
        clearTimeout(revealTimer);
        revealTimer = null;
        revealDone = null;
        resolve();
      };
      revealDone = finish;
      revealTimer = setTimeout(finish, REDUCE_MOTION ? 0 : blocks.length * gap + 350);
    });
  }

  // ---------- Voice: the Listen button (browser speech, no API key needed) ----------
  const listenBtn = document.getElementById("listen-btn");
  const listenLabel = document.getElementById("listen-label");
  const synth = window.speechSynthesis;
  const VOICE_SUPPORTED = Boolean(synth) && typeof window.SpeechSynthesisUtterance === "function";

  let speakToken = 0;   // changes every time speech starts or stops, so old callbacks are ignored
  let labelTimer = null;

  // If most letters belong to one of these scripts, the answer is read in that language
  const SCRIPT_LANGS = [
    [/[\u0C00-\u0C7F]/, "te-IN"], // Telugu
    [/[\u0900-\u097F]/, "hi-IN"], // Hindi
    [/[\u0B80-\u0BFF]/, "ta-IN"], // Tamil
    [/[\u0C80-\u0CFF]/, "kn-IN"], // Kannada
    [/[\u0D00-\u0D7F]/, "ml-IN"], // Malayalam
  ];

  function detectLanguage(text) {
    const letters = text.match(/\p{L}/gu) || [];
    if (!letters.length) return "en-US";
    for (const [pattern, lang] of SCRIPT_LANGS) {
      const count = letters.filter((ch) => pattern.test(ch)).length;
      if (count / letters.length > 0.3) return lang;
    }
    return "en-US";
  }

  // Remove Markdown symbols so the voice never says "asterisk" or "hash"
  function cleanForSpeech(text) {
    return text
      .replace(/```[\s\S]*?```/g, " ")
      .replace(/`([^`]*)`/g, "$1")
      .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
      .replace(/https?:\/\/\S+/g, " ")
      .split(/\r?\n/)
      .map((line) =>
        line
          .replace(/^\s*(?:[-*•]|\d+[.)])\s+/, "")
          .replace(/^\s*#+\s*/, "")
          .replace(/[*_~>|#]/g, "")
          .trim()
      )
      .filter(Boolean)
      .map((line) => (/[.!?:;।]$/.test(line) ? line : line + ".")) // a full stop makes the voice pause
      .join(" ")
      .replace(/\s+/g, " ")
      .trim();
  }

  // Browsers cut off very long speech, so the answer is read in short pieces
  function splitIntoChunks(text, max = 180) {
    const sentences = text.match(/[^.!?।]+[.!?।]*\s*/g) || [text];
    const chunks = [];
    let current = "";
    for (const sentence of sentences) {
      if ((current + sentence).length > max && current) {
        chunks.push(current.trim());
        current = "";
      }
      current += sentence;
      while (current.length > max) {
        let cut = current.lastIndexOf(" ", max);
        if (cut < 1) cut = max;
        chunks.push(current.slice(0, cut).trim());
        current = current.slice(cut);
      }
    }
    if (current.trim()) chunks.push(current.trim());
    return chunks;
  }

  function pickVoice(lang) {
    const voices = synth.getVoices();
    if (!voices.length) return { voice: null, known: false }; // voices not loaded yet
    const wanted = lang.toLowerCase();
    const normal = (v) => v.lang.toLowerCase().replace("_", "-");
    const rank = (v) => (/natural/i.test(v.name) ? 0 : /google/i.test(v.name) ? 1 : 2);
    const matches = voices
      .filter((v) => normal(v).startsWith(wanted.slice(0, 2)))
      .sort((a, b) => (normal(b) === wanted) - (normal(a) === wanted) || rank(a) - rank(b));
    return { voice: matches[0] || null, known: true };
  }

  function flashListenLabel(text, ms = 1800) {
    listenLabel.textContent = text;
    clearTimeout(labelTimer);
    labelTimer = setTimeout(() => {
      if (!app.classList.contains("speaking")) listenLabel.textContent = "Listen";
    }, ms);
  }

  function stopSpeaking() {
    speakToken += 1;
    if (VOICE_SUPPORTED) synth.cancel();
    app.classList.remove("speaking");
    listenLabel.textContent = "Listen";
  }

  function startSpeaking() {
    const text = cleanForSpeech(lastAnswer);
    if (!text) return;
    const lang = detectLanguage(text);
    const { voice, known } = pickVoice(lang);

    if (known && !voice && lang !== "en-US") {
      flashListenLabel("No voice", 2500);
      statusEl.textContent = "No voice for this language is installed on this device.";
      return;
    }

    const token = ++speakToken;
    if (synth.speaking || synth.pending) synth.cancel();
    app.classList.add("speaking");
    listenLabel.textContent = "Stop";

    const chunks = splitIntoChunks(text);
    chunks.forEach((chunk, index) => {
      const utterance = new SpeechSynthesisUtterance(chunk);
      utterance.lang = voice ? voice.lang : lang;
      if (voice) utterance.voice = voice;
      if (index === chunks.length - 1) {
        utterance.onend = () => {
          if (token !== speakToken) return;
          app.classList.remove("speaking");
          listenLabel.textContent = "Listen";
        };
      }
      utterance.onerror = () => {
        if (token === speakToken) stopSpeaking();
      };
      synth.speak(utterance);
    });
  }

  if (VOICE_SUPPORTED) {
    synth.getVoices(); // starts loading the voice list
  } else {
    listenBtn.disabled = true;
    listenLabel.textContent = "No voice";
    listenBtn.title = "This browser does not support speech.";
  }

  listenBtn.addEventListener("click", () => {
    if (!VOICE_SUPPORTED) return;
    if (app.classList.contains("speaking")) {
      stopSpeaking();
      return;
    }
    if (busy) {
      flashListenLabel("Please wait");
      return;
    }
    if (!lastAnswer) {
      flashListenLabel("Ask first");
      return;
    }
    startSpeaking();
  });

  window.addEventListener("pagehide", stopSpeaking);

  // ---------- Send a question ----------
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (busy) return;

    const message = questionInput.value.trim();
    if (!message) {
      showFormError("Type a question first.");
      questionInput.focus();
      return;
    }
    showFormError("");

    stopSpeaking();
    const myEpoch = epoch;
    setBusy(true);
    setMood("thinking");
    askedQuestion.textContent = message;
    modelInfo.textContent = "";
    statusEl.textContent = "";
    lastAnswer = "";
    showAnswer("Thinking…", "placeholder");

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, history: history.slice(-MAX_HISTORY) }),
      });

      const data = await response.json().catch(() => ({}));
      if (myEpoch !== epoch) return; // "New conversation" was pressed meanwhile
      if (!response.ok) throw new Error(readError(data));

      const answer = String(data.answer || "");

      // Remember this exchange for the next question
      history.push(
        { role: "user", text: message.slice(0, MAX_TEXT_LENGTH) },
        { role: "model", text: answer.slice(0, MAX_TEXT_LENGTH) }
      );
      history = history.slice(-MAX_HISTORY);
      lastAnswer = answer;
      questionInput.value = "";

      await showFormattedAnswer(answer);
      if (myEpoch !== epoch) return;

      modelInfo.textContent = data.model_used || "";
      statusEl.textContent = "Answer ready.";
      setMood("happy");
      backToIdleAfter(1400);
    } catch (error) {
      if (myEpoch !== epoch) return;
      const text =
        error instanceof TypeError
          ? "Could not reach the server. Please check that it is running."
          : error.message;
      showAnswer(text, "error");
      statusEl.textContent = text;
      setMood("oops");
      backToIdleAfter(2500);
    } finally {
      if (myEpoch === epoch) {
        setBusy(false);
        questionInput.focus();
      }
    }
  });

  // ---------- Enter sends, Shift+Enter makes a new line ----------
  questionInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      form.requestSubmit();
    }
  });

  questionInput.addEventListener("input", () => showFormError(""));

  // ---------- Mascot waves when pressed ----------
  mascot.addEventListener("click", () => {
    if (busy) return;
    setMood("happy");
    backToIdleAfter(1100);
  });

  // ---------- New conversation ----------
  newChatBtn.addEventListener("click", () => {
    stopSpeaking();
    epoch += 1;
    clearTimeout(idleTimer);
    if (revealDone) revealDone();
    history = [];
    lastAnswer = "";
    questionInput.value = "";
    askedQuestion.textContent = "";
    modelInfo.textContent = "";
    statusEl.textContent = "";
    showFormError("");
    showAnswer("Your answer will appear here.", "placeholder");
    setBusy(false);
    setMood("idle");
    questionInput.focus();
  });
})();