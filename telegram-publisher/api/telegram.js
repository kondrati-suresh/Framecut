import { Readable } from "node:stream";
import { google } from "googleapis";

const SYSTEM_PROMPT = `You are WOW3D AI, the user's personal YouTube Shorts & faceless channel assistant inside Telegram for WOW3D (@WOW3D-1645).
Your content style blends @explainermonkee (technical 3D hardware/engineering/space breakdowns) and @zackdfilms (viral 3D science, human-body, "what if", and gripping story explainers).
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

function getYouTubeClient() {
  const oauth2 = new google.auth.OAuth2(
    process.env.YT_CLIENT_ID,
    process.env.YT_CLIENT_SECRET
  );
  oauth2.setCredentials({ refresh_token: process.env.YT_REFRESH_TOKEN });
  return google.youtube({ version: "v3", auth: oauth2 });
}

function parseCaption(caption = "") {
  const lines = caption.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  let title = "WOW3D Short #Shorts";
  let description = caption.trim();

  const titleIdx = lines.findIndex((l) => /^title:/i.test(l));
  if (titleIdx !== -1 && lines[titleIdx + 1]) {
    title = lines[titleIdx + 1];
  } else if (lines.length > 0 && !/^🎬/.test(lines[0])) {
    title = lines[0];
  } else if (lines.length > 1) {
    title = lines[1];
  }

  if (!/#shorts/i.test(title)) {
    title = `${title.slice(0, 90)} #Shorts`;
  }
  if (!/#shorts/i.test(description)) {
    description = `${description}\n\n#Shorts`;
  }
  return { title: title.slice(0, 100), description: description.slice(0, 5000) };
}

async function uploadTelegramVideoToYouTube(fileId, caption) {
  if (!process.env.YT_REFRESH_TOKEN || !process.env.YT_CLIENT_ID || !process.env.YT_CLIENT_SECRET) {
    throw new Error("YouTube OAuth is not connected yet. Authorize WOW3D (@WOW3D-1645) first.");
  }

  const token = process.env.TELEGRAM_BOT_TOKEN;
  const fileInfo = await tgCall("getFile", { file_id: fileId });
  const filePath = fileInfo?.result?.file_path;
  if (!filePath) {
    throw new Error(`Telegram getFile failed (file may exceed 20MB Bot API limit): ${JSON.stringify(fileInfo)}`);
  }

  const fileResp = await fetch(`https://api.telegram.org/file/bot${token}/${filePath}`);
  if (!fileResp.ok) {
    throw new Error(`Failed to download video from Telegram: ${fileResp.status}`);
  }
  const buffer = Buffer.from(await fileResp.arrayBuffer());

  const youtube = getYouTubeClient();
  // Verify target channel matches WOW3D if WOW3D_CHANNEL_ID is configured
  const expectedChannel = (process.env.WOW3D_CHANNEL_ID || "").trim();
  if (expectedChannel) {
    const ch = await youtube.channels.list({ part: ["id", "snippet"], mine: true });
    const actualId = ch.data.items?.[0]?.id;
    if (actualId !== expectedChannel) {
      throw new Error(`Channel mismatch: authenticated ${actualId} != expected WOW3D ${expectedChannel}`);
    }
  }

  const { title, description } = parseCaption(caption);
  const res = await youtube.videos.insert({
    part: ["snippet", "status"],
    requestBody: {
      snippet: {
        title,
        description,
        categoryId: "24",
      },
      status: {
        privacyStatus: "public",
        selfDeclaredMadeForKids: false,
      },
    },
    media: {
      mimeType: "video/mp4",
      body: Readable.from(buffer),
    },
  });

  return `https://youtube.com/shorts/${res.data.id}`;
}

async function triggerGitHubWorkflow(count = "1", idea = "") {
  const ghToken = process.env.GITHUB_TOKEN;
  const repo = process.env.GITHUB_REPO || "kondrati-suresh/Framecut";
  if (!ghToken) return "GITHUB_TOKEN is not set on Vercel.";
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
      ? `Started rendering ${count} MP4 Short(s) in the cloud for: "${idea}". I'll send the finished video file here when ready!`
      : `Started rendering ${count} MP4 Short(s) in the cloud! I'll send the finished video file(s) here when ready!`;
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
  if (!apiKey) return "Add GEMINI_API_KEY to Vercel to enable 24/7 AI chat.";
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
  const msg = update.channel_post || update.message;
  if (!msg) return res.status(200).json({ ok: true });

  const chatId = msg.chat?.id;
  const chatTitle = (msg.chat?.title || "").trim();
  const ownerChatId = process.env.TELEGRAM_CHAT_ID;
  const studioChatId = process.env.YOUTUBE_STUDIO_CHAT_ID;

  // Handle videos posted to the "YouTube Studio" channel/group
  const isStudioChat =
    (studioChatId && String(chatId) === String(studioChatId)) ||
    chatTitle.toLowerCase() === "youtube studio";

  if (isStudioChat && msg.video?.file_id) {
    try {
      const ytUrl = await uploadTelegramVideoToYouTube(msg.video.file_id, msg.caption || "");
      await tgCall("sendMessage", {
        chat_id: ownerChatId || chatId,
        text: `Published to WOW3D YouTube!\n${ytUrl}`,
      });
    } catch (err) {
      await tgCall("sendMessage", {
        chat_id: ownerChatId || chatId,
        text: `YouTube Studio upload failed:\n${err.message}`,
      });
    }
    return res.status(200).json({ ok: true });
  }

  // Only allow owner's direct chat for commands & AI chat
  if (!chatId || (ownerChatId && String(chatId) !== String(ownerChatId))) {
    return res.status(200).json({ ok: true });
  }

  const rawText = (msg.text || "").trim();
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
        "• Forward any video + description to your 'YouTube Studio' Telegram channel to auto-post to WOW3D!",
    });
    return res.status(200).json({ ok: true });
  }

  if (upper === "/GENERATE" || upper === "GENERATE") {
    const out = await triggerGitHubWorkflow("4", "");
    await tgCall("sendMessage", { chat_id: chatId, text: out });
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
    const out = await triggerGitHubWorkflow("1", idea);
    await tgCall("sendMessage", { chat_id: chatId, text: out });
    return res.status(200).json({ ok: true });
  }

  if (upper === "/STATUS") {
    const out = await getLatestRunStatus();
    await tgCall("sendMessage", { chat_id: chatId, text: out });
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
      const out = await triggerGitHubWorkflow(reqVideo.count, reqVideo.idea);
      await tgCall("sendMessage", { chat_id: chatId, text: out });
      return res.status(200).json({ ok: true });
    }
    const reply = await askGemini(rawText);
    await tgCall("sendMessage", { chat_id: chatId, text: reply.slice(0, 4000) });
  }

  return res.status(200).json({ ok: true });
}
