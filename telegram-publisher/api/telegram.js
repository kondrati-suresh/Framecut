import { google } from "googleapis";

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
  const text = (message?.text || "").trim().toUpperCase();

  if (data.startsWith("POST:") || text === "/POST" || text === "POST") {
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
        text: "No staged private Shorts found in STAGED_VIDEO_IDS.",
      });
      return res.status(200).json({ ok: true });
    }

    const urls = await publishPrivateVideos(videoIds);
    await tgCall("sendMessage", {
      chat_id: chatId,
      text: `Published ${urls.length} Short(s) publicly:\n${urls.join("\n")}`,
    });
  }

  return res.status(200).json({ ok: true });
}
