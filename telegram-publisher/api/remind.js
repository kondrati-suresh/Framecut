export default async function handler(req, res) {
  const token = process.env.TELEGRAM_BOT_TOKEN;
  const chatId = process.env.TELEGRAM_CHAT_ID;
  const stagedIds = (process.env.STAGED_VIDEO_IDS || "").trim();

  if (!token || !chatId) {
    return res.status(500).json({ error: "Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID" });
  }

  const previewLinks = stagedIds
    ? stagedIds
        .split(",")
        .map((id) => `https://studio.youtube.com/video/${id.trim()}/edit`)
        .join("\n")
    : "No staged videos set in STAGED_VIDEO_IDS.";

  const resp = await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      chat_id: chatId,
      text: `Daily Shorts Review Ready!\n\nPreview your staged Shorts:\n${previewLinks}\n\nTap Post Now to publish them publicly (works even if your laptop is off).`,
      reply_markup: {
        inline_keyboard: [
          [
            {
              text: "Post Now",
              callback_data: `POST:${stagedIds}`,
            },
          ],
        ],
      },
    }),
  });

  const data = await resp.json();
  return res.status(resp.ok ? 200 : 500).json(data);
}
