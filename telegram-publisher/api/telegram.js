const SYSTEM_PROMPT = `You are WOW3D AI, the user's personal YouTube Shorts & faceless channel assistant inside Telegram for the WOW3D (@WOW3D-1645) channel.
You help brainstorm viral science/universal-truth and mystery/sci-fi Shorts topics, hooks, scripts, and growth tips.
Videos are generated in the cloud and delivered straight to Telegram with Title, Description, and Hashtags so the owner can upload them manually to @WOW3D-1645.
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

async function triggerGitHubWorkflow(count = "4", idea = "") {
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
      ? `Started generating ${count} Short(s) in the cloud featuring your idea: "${idea}". I'll send the finished MP4s + titles here when ready (~5-10 min)!`
      : `Started generating ${count} new trending Shorts in the cloud! I'll send the finished MP4s + titles here when ready (~5-10 min)!`;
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
        "• /generate — generate 4 new Shorts & send MP4s here\n" +
        "• /manual <your idea> — generate Shorts from your custom idea\n" +
        "• /ideas — get 5 fresh viral topic ideas\n" +
        "• /status — check latest cloud generation run\n" +
        "• Or just chat with me anytime (even with your laptop off)!",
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
    const reply = await askGemini(rawText);
    await tgCall("sendMessage", { chat_id: chatId, text: reply.slice(0, 4000) });
  }

  return res.status(200).json({ ok: true });
}
