export default async function handler(req, res) {
  const phoneId = process.env.WHATSAPP_PHONE_ID;
  const token = process.env.WHATSAPP_TOKEN;
  const to = process.env.WHATSAPP_RECIPIENT || "919841089841";
  const stagedIds = (process.env.STAGED_VIDEO_IDS || "").trim();

  if (!phoneId || !token) {
    return res.status(500).json({ error: "Missing WHATSAPP_PHONE_ID or WHATSAPP_TOKEN" });
  }

  const previewLinks = stagedIds
    ? stagedIds
        .split(",")
        .map((id) => `https://studio.youtube.com/video/${id.trim()}/edit`)
        .join("\n")
    : "No staged videos set in STAGED_VIDEO_IDS.";

  const payload = {
    messaging_product: "whatsapp",
    to,
    type: "interactive",
    interactive: {
      type: "button",
      body: {
        text: `Daily Shorts Review Ready!\n\nPreview your staged Shorts:\n${previewLinks}\n\nTap Post Now to publish them publicly (works even if your laptop is off).`,
      },
      action: {
        buttons: [
          {
            type: "reply",
            reply: {
              id: `POST:${stagedIds}`,
              title: "Post Now",
            },
          },
        ],
      },
    },
  };

  const resp = await fetch(`https://graph.facebook.com/v21.0/${phoneId}/messages`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });

  const data = await resp.json();
  return res.status(resp.ok ? 200 : 500).json(data);
}
