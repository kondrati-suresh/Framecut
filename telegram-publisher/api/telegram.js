const SYSTEM_PROMPT = `You are WOW3D AI, the user's personal YouTube Shorts & faceless channel assistant inside Telegram for WOW3D (@WOW3D-1645).
You help brainstorm viral science/universal-truth and mystery/sci-fi Shorts topics, hooks, scripts, and growth tips.
Keep replies concise, practical, and friendly.
Commands available: /generate, /manual <idea>, /ideas, /status, /help.`;

async function tgCall(method, body) {
  const token = process.env.TELEGRAM_BOT_TOKEN;
  const resp = await fetch(`https://api.telegram.org/bot${token}/${method}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return resp.json();
}

async function triggerGitHubWorkflow(count = "1", idea = "") {
  const ghToken = process.env.GITHUB_TOKEN;
  const repo = process.env.GITHUB_REPO || "kondrati-suresh/Framecut";
  if (!ghToken) {
    return "GITHUB_TOKEN is not set on Vercel.";
  }
  const resp = await fetch(
    `https://api.github.com/repos/${repo}/actions/workflows/daily_shorts.yml/dispatches`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${ghToken}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "wow3d-telegram-bot",
      },
      body: JSON.stringify({
        ref: "main",
        inputs: { count: String(count), idea: String(idea) },
      }),
    }
  );
  if (resp.status === 204) {
    return idea
      ? `Started rendering ${count} MP4 Short(s) in the cloud for: "${idea}". I'll send the finished video file here in ~1-3 min! (Check /status anytime)`
      : `Started rendering ${count} MP4 Short(s) in the cloud! I'll send the finished video file(s) here in ~1-3 min! (Check /status anytime)`;
  }
  const err = await resp.text();
  return `GitHub trigger failed (${resp.status}): ${err.slice(0, 200)}`;
}

async function getLatestRunStatus() {
  const ghToken = process.env.GITHUB_TOKEN;
  const repo = process.env.GITHUB_REPO || "kondrati-suresh/Framecut";
  if (!ghToken) return "GITHUB_TOKEN is not set on Vercel.";
  const resp = await fetch(
    `https://api.github.com/repos/${repo}/actions/runs?per_page=1`,
    {
      headers: {
        Authorization: `Bearer ${ghToken}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "wow3d-telegram-bot",
      },
    }
  );
  const data = await resp.json();
  const run = data?.workflow_runs?.[0];
  if (!run) return "No cloud runs found yet.";
  return `Latest cloud run:\n• Status: ${run.status}\n• Conclusion: ${run.conclusion || "running"}\n• Link: ${run.html_url}`;
}

async function askGemini(userText) {
  const apiKey = process.env.GEMINI_API_KEY;
  if (!apiKey) {
    return "Add GEMINI_API_KEY to Vercel to enable 24/7 AI chat.";
  }
  const resp = await fetch(
    `https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key=${apiKey}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        systemInstruction: { parts: [{ text: SYSTEM_PROMPT }] },
        contents: [{ role: "user", parts: [{ text: userText }] }],
      }),
    }
  );
  const data = await resp.json();
  return data?.candidates?.[0]?.content?.parts?.[0]?.text || `Gemini error: ${JSON.stringify(data).slice(0, 200)}`;
}

function detectVideoRequest(text) {
  const lower = text.toLowerCase();
  const wantsVideo = /\b(generate|create|make|render|send|give|post)\b/.test(lower) && /\b(video|videos|short|shorts|clip|clips)\b/.test(lower);
  if (!wantsVideo) return null;
  const countMatch = lower.match(/\b([1-4])\b/);
  const count = countMatch ? countMatch[1] : "1";
  // Extract topic if user wrote "about <topic>" or "on <topic>"
  const topicMatch = text.match(/\b(?:about|on|for)\s+(.+)/i);
  const idea = topicMatch ? topicMatch[1].trim() : "";
  return { count, idea };
}

export default async function handler(req, res) {
  if (req.method === "GET") {
    return res.status(200).json({ ok: true, service: "wow3d-telegram-generator" });
  }
  if (req.method !== "POST") {
    return res.status(405).send("Method Not Allowed");
  }

  const update = req.body || {};
  const message = update.message;
  const chatId = message?.chat?.id;
  const allowedChat = process.env.TELEGRAM_CHAT_ID;
  if (!chatId || (allowedChat && String(chatId) !== String(allowedChat))) {
    return res.status(200).json({ ok: true });
  }

  const rawText = (message?.text || "").trim();
  const upper = rawText.toUpperCase();

  if (upper === "/START" || upper === "/HELP") {
    await tgCall("sendMessage", {
      chat_id: chatId,
      text:
        "WOW3D Cloud Shorts Generator is ready!\n\n" +
        "• /generate — render & send 4 new MP4 Shorts\n" +
        "• /manual <your idea> — render 1 MP4 Short from your idea\n" +
        "• /ideas — get 5 viral topic ideas\n" +
        "• /status — check latest cloud render run\n" +
        "• Or just say 'make a video about ...'!",
    });
    return res.status(200).json({ ok: true });
  }

  if (upper === "/GENERATE" || upper === "GENERATE") {
    const msg = await triggerGitHubWorkflow("4", "");
    await tgCall("sendMessage", { chat_id: chatId, text: msg });
    return res.status(200).json({ ok: true });
  }

  if (upper.startsWith("/MANUAL")) {
    const idea = rawText.slice(7).trim();
    if (!idea) {
      await tgCall("sendMessage", {
        chat_id: chatId,
        text: "Usage: /manual The Hotel Room That Doesn't Exist",
      });
      return res.status(200).json({ ok: true });
    }
    const msg = await triggerGitHubWorkflow("1", idea);
    await tgCall("sendMessage", { chat_id: chatId, text: msg });
    return res.status(200).json({ ok: true });
  }

  if (upper === "/STATUS") {
    const msg = await getLatestRunStatus();
    await tgCall("sendMessage", { chat_id: chatId, text: msg });
    return res.status(200).json({ ok: true });
  }

  if (upper === "/IDEAS") {
    const reply = await askGemini("Give me 5 fresh, viral 30-second YouTube Shorts ideas mixing science facts/universal truths and eerie mystery stories for WOW3D.");
    await tgCall("sendMessage", { chat_id: chatId, text: reply.slice(0, 4000) });
    return res.status(200).json({ ok: true });
  }

  if (rawText) {
    const reqVideo = detectVideoRequest(rawText);
    if (reqVideo) {
      const msg = await triggerGitHubWorkflow(reqVideo.count, reqVideo.idea);
      await tgCall("sendMessage", { chat_id: chatId, text: msg });
      return res.status(200).json({ ok: true });
    }
    const reply = await askGemini(rawText);
    await tgCall("sendMessage", { chat_id: chatId, text: reply.slice(0, 4000) });
  }

  return res.status(200).json({ ok: true });
}
