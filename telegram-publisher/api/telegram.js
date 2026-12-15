import { google } from "googleapis";

const SYSTEM_PROMPT = `You are FrameCut AI, the user's personal YouTube Shorts & faceless channel assistant inside Telegram.
You help brainstorm viral science/universal-truth and mystery/sci-fi Shorts topics, hooks, scripts, and channel growth tips.
Keep replies concise, practical, and friendly.
If the user asks to generate new videos now, tell them they can send /generate (if GITHUB_TOKEN is configured) or run the GitHub Actions workflow.
If the user wants to publish staged private Shorts, tell them to tap Post Now or send /post.`;

function getYouTubeClient() {
  const oauth2 = new google.auth.OAuth2(
    process.env.YT_CLIENT_ID,
    process.env.YT_CLIENT_SECRET
  );
  oauth2.setCredentials({ refresh_token: process.env.YT_REFRESH_TOKEN });
  return google.youtube({ version: "v3", auth: oauth2 });
}

async function tgCall(method, body) {
  const token = process.env.TELEGRAM_BOT_TOKEN;
  const resp = await fetch(`https://api.telegram.org/bot${token}/${method}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return resp.json();
}

async function publishPrivateVideos(videoIds) {
  const youtube = getYouTubeClient();
  const published = [];
  for (const id of videoIds) {
    const existing = await youtube.videos.list({ part: ["status"], id: [id] });
    const status = existing.data.items?.[0]?.status;
    if (!status) continue;
    await youtube.videos.update({
      part: ["status"],
      requestBody: {
        id,
        status: { ...status, privacyStatus: "public" },
      },
    });
    published.push(`https://youtube.com/shorts/${id}`);
  }
  return published;
}

async function triggerGitHubWorkflow() {
  const ghToken = process.env.GITHUB_TOKEN;
  const repo = process.env.GITHUB_REPO || "kondrati-suresh/Framecut";
  if (!ghToken) {
    return "GITHUB_TOKEN is not set on Vercel yet. Add a GitHub Personal Access Token (Actions: Read & Write) to Vercel env vars to trigger generation from Telegram.";
  }
  const resp = await fetch(
    `https://api.github.com/repos/${repo}/actions/workflows/daily_shorts.yml/dispatches`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${ghToken}`,
        Accept: "application/vnd.github+json",
        "User-Agent": "framecut-telegram-bot",
      },
      body: JSON.stringify({ ref: "main" }),
    }
  );
  if (resp.status === 204) {
    return "Started generating 4 new trending Shorts in the cloud! I'll send the video previews + Post Now button here when they finish (~5-10 min).";
  }
  const err = await resp.text();
  return `GitHub trigger failed (${resp.status}): ${err.slice(0, 200)}`;
}

async function askGemini(userText) {
  const apiKey = process.env.GEMINI_API_KEY;
  if (!apiKey) {
    return "Chat AI is almost ready! Add GEMINI_API_KEY to Vercel (framecut-telegram-publisher -> Settings -> Environment Variables) so I can reply to your messages 24/7 even when your laptop is off.";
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
  const reply = data?.candidates?.[0]?.content?.parts?.[0]?.text;
  return reply || `Gemini error: ${JSON.stringify(data).slice(0, 200)}`;
}

export default async function handler(req, res) {
  if (req.method === "GET") {
    return res.status(200).json({ ok: true, service: "framecut-telegram-publisher" });
  }

  if (req.method !== "POST") {
    return res.status(405).send("Method Not Allowed");
  }

  const update = req.body || {};
  const callback = update.callback_query;
  const message = update.message;

  const chatId = callback?.message?.chat?.id || message?.chat?.id;
  const allowedChat = process.env.TELEGRAM_CHAT_ID;
  if (!chatId || (allowedChat && String(chatId) !== String(allowedChat))) {
    return res.status(200).json({ ok: true });
  }

  const data = callback?.data || "";
  const rawText = (message?.text || "").trim();
  const upper = rawText.toUpperCase();

  if (data.startsWith("POST:") || upper === "/POST" || upper === "POST") {
    const idsRaw = data.startsWith("POST:")
      ? data.slice(5)
      : process.env.STAGED_VIDEO_IDS || "";
    const videoIds = idsRaw.split(",").map((s) => s.trim()).filter(Boolean);

    if (callback?.id) {
      await tgCall("answerCallbackQuery", {
        callback_query_id: callback.id,
        text: "Publishing your Shorts...",
      });
    }

    if (!videoIds.length) {
      await tgCall("sendMessage", {
        chat_id: chatId,
        text: "No staged private Shorts found to publish.",
      });
      return res.status(200).json({ ok: true });
    }

    const urls = await publishPrivateVideos(videoIds);
    await tgCall("sendMessage", {
      chat_id: chatId,
      text: `Published ${urls.length} Short(s) publicly:\n${urls.join("\n")}`,
    });
    return res.status(200).json({ ok: true });
  }

  if (upper === "/HELP" || upper === "/START") {
    await tgCall("sendMessage", {
      chat_id: chatId,
      text:
        "FrameCut Cloud Assistant is ready!\n\n" +
        "• Chat with me normally anytime (even with your laptop off)\n" +
        "• /generate — generate 4 new Shorts in the cloud\n" +
        "• /post — publish staged private Shorts\n" +
        "• /help — show this menu",
    });
    return res.status(200).json({ ok: true });
  }

  if (upper === "/GENERATE" || upper === "GENERATE") {
    const msg = await triggerGitHubWorkflow();
    await tgCall("sendMessage", { chat_id: chatId, text: msg });
    return res.status(200).json({ ok: true });
  }

  if (rawText) {
    const reply = await askGemini(rawText);
    await tgCall("sendMessage", { chat_id: chatId, text: reply.slice(0, 4000) });
  }

  return res.status(200).json({ ok: true });
}
