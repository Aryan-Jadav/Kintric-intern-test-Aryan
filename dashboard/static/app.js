(() => {
  "use strict";

  const MAX_QUESTION = 500;
  const SOURCE_LABELS = {
    llm: "Model + guide",
    offline: "Offline retrieval",
    guardrail: "Guardrail",
  };
  const STATE_LABELS = {
    active: "Active",
    closing_soon: "Closing soon",
    ended: "Ended",
  };

  const chatLog = document.getElementById("chat-log");
  const askForm = document.getElementById("ask-form");
  const questionInput = document.getElementById("question");
  const askButton = document.getElementById("ask-button");
  const charCount = document.getElementById("char-count");
  const offlineToggle = document.getElementById("offline-toggle");
  const newChatButton = document.getElementById("new-chat");
  const accessForm = document.getElementById("access-form");
  const enrolledInput = document.getElementById("enrolled");
  const todayInput = document.getElementById("today");
  const extensionInput = document.getElementById("extension-used");
  const accessResult = document.getElementById("access-result");
  const toast = document.getElementById("toast");

  let busy = false;
  let accessBusy = false;
  let requestToken = 0;
  let toastTimer = null;

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) {
      element.className = className;
    }
    if (text !== undefined) {
      element.textContent = text;
    }
    return element;
  }

  function citationRow(citations) {
    const row = node("div", "citation-row");
    if (!Array.isArray(citations)) {
      return row;
    }
    citations.forEach((citation) => {
      if (typeof citation === "string" && citation.trim()) {
        row.append(node("span", "citation-chip", citation));
      }
    });
    return row;
  }

  function scrollToLatest() {
    requestAnimationFrame(() => {
      chatLog.scrollTo({ top: chatLog.scrollHeight, behavior: "smooth" });
    });
  }

  function showToast(message) {
    toast.textContent = message;
    toast.classList.add("is-visible");
    if (toastTimer) {
      window.clearTimeout(toastTimer);
    }
    toastTimer = window.setTimeout(() => {
      toast.classList.remove("is-visible");
    }, 4500);
  }

  function setBusy(value) {
    busy = value;
    askButton.disabled = value;
    askButton.querySelector("span").textContent = value ? "Thinking…" : "Ask guide";
    askForm.setAttribute("aria-busy", String(value));
  }

  function addUserMessage(text) {
    const article = node("article", "message user");
    const bubble = node("div", "bubble");
    bubble.append(node("p", "", text));
    article.append(bubble);
    chatLog.append(article);
    scrollToLatest();
  }

  function addTyping() {
    const article = node("article", "message assistant");
    const avatar = node("div", "avatar", "K");
    avatar.setAttribute("aria-hidden", "true");
    const bubble = node("div", "bubble");
    bubble.append(node("div", "message-label", "Course assistant"));
    const dots = node("div", "typing");
    dots.setAttribute("aria-label", "Assistant is thinking");
    for (let index = 0; index < 3; index += 1) {
      dots.append(node("span", "typing-dot"));
    }
    bubble.append(dots);
    article.append(avatar, bubble);
    chatLog.append(article);
    scrollToLatest();
    return article;
  }

  function addAssistantMessage(data) {
    const source =
      typeof data.source === "string" &&
      Object.prototype.hasOwnProperty.call(SOURCE_LABELS, data.source)
        ? data.source
        : "offline";
    const sourceLabel = SOURCE_LABELS[source];
    const answerable = data.answerable === true;
    const text =
      typeof data.text === "string" && data.text.trim()
        ? data.text
        : "The assistant did not return an answer.";

    const article = node("article", "message assistant");
    const avatar = node("div", "avatar", "K");
    avatar.setAttribute("aria-hidden", "true");
    const bubble = node("div", "bubble");

    const meta = node("div", "answer-meta");
    const badge = node(
      "span",
      `source-badge source-${source}`,
      answerable ? sourceLabel : "Declined safely"
    );
    meta.append(badge);
    meta.append(
      node(
        "span",
        "source-note",
        answerable ? "Citations checked in code" : "No answer was invented"
      )
    );

    bubble.append(meta, node("p", "answer-text", text));

    if (answerable && Array.isArray(data.citations) && data.citations.length > 0) {
      bubble.append(citationRow(data.citations));
    }

    if (answerable && typeof data.unanswered_part === "string" && data.unanswered_part.trim()) {
      bubble.append(
        node("p", "unanswered", `The guide does not cover: ${data.unanswered_part}`)
      );
    }

    const why = document.createElement("details");
    why.className = "why";
    why.append(node("summary", "", "How this answer was checked"));
    let explanation;
    if (!answerable) {
      explanation = data.note
        ? `Declined safely (${data.note}). A decline is preferred to inventing an answer.`
        : "Declined safely: the guide does not cover this question.";
    } else if (data.note) {
      explanation = `Validation note: ${data.note}. The answer is shown only after the citation and number checks pass.`;
    } else {
      explanation =
        "Every citation must exist in the guide, and every number in an answer must appear in a cited section.";
    }
    why.append(node("p", "", explanation));
    bubble.append(why);

    article.append(avatar, bubble);
    chatLog.append(article);
    scrollToLatest();
  }

  function addErrorMessage(message) {
    const article = node("article", "message assistant");
    const avatar = node("div", "avatar", "K");
    avatar.setAttribute("aria-hidden", "true");
    const bubble = node("div", "bubble error-bubble");
    bubble.append(
      node("div", "message-label", "Connection problem"),
      node("p", "", message)
    );
    article.append(avatar, bubble);
    chatLog.append(article);
    scrollToLatest();
  }

  async function ask(text) {
    if (busy) {
      return;
    }
    const question = String(text || "").trim();
    if (!question) {
      questionInput.focus();
      return;
    }
    if (question.length > MAX_QUESTION) {
      showToast(`Questions are limited to ${MAX_QUESTION} characters.`);
      return;
    }

    const token = requestToken + 1;
    requestToken = token;
    addUserMessage(question);
    questionInput.value = "";
    updateCharCount();

    const typing = addTyping();
    setBusy(true);

    try {
      const response = await fetch("/api/ask", {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          question,
          offline: Boolean(offlineToggle.checked),
        }),
      });
      const data = await response.json().catch(() => ({}));
      const payload = data && typeof data === "object" ? data : {};
      if (!response.ok) {
        throw new Error(payload.error || "The assistant could not answer that question.");
      }
      if (token !== requestToken) {
        return;
      }
      typing.remove();
      addAssistantMessage(payload);
    } catch (error) {
      if (token !== requestToken) {
        return;
      }
      typing.remove();
      const message =
        error instanceof Error ? error.message : "The assistant could not answer that question.";
      addErrorMessage(message);
      showToast(message);
    } finally {
      if (token === requestToken) {
        setBusy(false);
        questionInput.focus();
      }
    }
  }

  function updateCharCount() {
    charCount.textContent = `${questionInput.value.length} / ${MAX_QUESTION}`;
  }

  function resetChat() {
    requestToken += 1;
    setBusy(false);
    chatLog.querySelectorAll(".message:not(.intro)").forEach((message) => message.remove());
    questionInput.value = "";
    updateCharCount();
    chatLog.scrollTo({ top: 0, behavior: "auto" });
    questionInput.focus();
  }

  function daysLabel(days) {
    if (typeof days !== "number" || Number.isNaN(days)) {
      return "";
    }
    if (days === 0) {
      return "Ends today";
    }
    const unit = Math.abs(days) === 1 ? "day" : "days";
    return days < 0 ? `${Math.abs(days)} ${unit} ago` : `${days} ${unit} left`;
  }

  function renderAccess(data) {
    const stateClass =
      data.state === "closing_soon"
        ? "closing"
        : data.state === "active" || data.state === "ended"
          ? data.state
          : "";
    if (stateClass) {
      accessResult.dataset.state = stateClass;
    } else {
      delete accessResult.dataset.state;
    }

    accessResult.replaceChildren();
    const summary = node("div", "access-summary");
    summary.append(
      node("span", "state-badge", STATE_LABELS[data.state] || data.state || "Status"),
      node("span", "days-left", daysLabel(data.days_left))
    );

    const dateLine = node("p", "access-date");
    dateLine.append(
      document.createTextNode("Access ends "),
      node("strong", "", data.access_ends_display || data.access_ends || "unknown")
    );

    accessResult.append(
      summary,
      dateLine,
      node("p", "access-message", data.message || ""),
      citationRow(data.citations)
    );
  }

  function renderAccessError(message) {
    delete accessResult.dataset.state;
    accessResult.replaceChildren(node("p", "result-empty access-error", message));
    showToast(message);
  }

  askForm.addEventListener("submit", (event) => {
    event.preventDefault();
    ask(questionInput.value);
  });

  questionInput.addEventListener("input", updateCharCount);
  questionInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      ask(questionInput.value);
    }
  });

  chatLog.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof Element)) {
      return;
    }
    const suggestion = target.closest("[data-question]");
    if (suggestion) {
      ask(suggestion.dataset.question || "");
    }
  });

  newChatButton.addEventListener("click", resetChat);

  function syncEnrolmentMax() {
    if (todayInput.value) {
      enrolledInput.max = todayInput.value;
    } else {
      enrolledInput.removeAttribute("max");
    }
  }

  todayInput.addEventListener("change", syncEnrolmentMax);
  syncEnrolmentMax();

  accessForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (accessBusy) {
      return;
    }
    if (!enrolledInput.value) {
      renderAccessError("Choose your enrolment date first.");
      enrolledInput.focus();
      return;
    }

    accessBusy = true;
    const button = accessForm.querySelector("button[type='submit']");
    const originalLabel = button.textContent;
    button.disabled = true;
    button.textContent = "Checking…";

    try {
      const response = await fetch("/api/access", {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          enrolled: enrolledInput.value,
          today: todayInput.value || null,
          extension_used: Boolean(extensionInput.checked),
        }),
      });
      const data = await response.json().catch(() => ({}));
      const payload = data && typeof data === "object" ? data : {};
      if (!response.ok) {
        throw new Error(payload.error || "Could not calculate the access deadline.");
      }
      renderAccess(payload);
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Could not calculate the access deadline.";
      renderAccessError(message);
    } finally {
      accessBusy = false;
      button.disabled = false;
      button.textContent = originalLabel;
    }
  });

  updateCharCount();
})();
