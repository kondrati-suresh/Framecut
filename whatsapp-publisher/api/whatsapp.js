import { google } from "googleapis";

function getYouTubeClient() {
  const oauth2 = new google.auth.OAuth2(
    process.env.YT_CLIENT_ID,
    process.env.YT_CLIENT_SECRET
  );
  oauth2.setCredentials({ refresh_token: process.env.YT_REFRESH_TOKEN });
  return google.youtube({ version: "v3", auth: oauth2 });
}

async function sendWhatsAppText(to, body) {
  const phoneId = process.env.WHATSAPP_PHONE_ID;
  const token = process.env.WHATSAPP_TOKEN;
  await fetch(`https://graph.facebook.com/v21.0/${phoneId}/messages`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      messaging_product: "whatsapp",
      to,
      type: "text",
      text: { body },
    }),
  });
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
    const mode = req.query["hub.mode"];
    const token = req.query["hub.verify_token"];
    const challenge = req.query["hub.challenge"];
    if (mode === "subscribe" && token === process.env.WHATSAPP_VERIFY_TOKEN) {
      return res.status(200).send(challenge);
    }
    return res.status(403).send("Forbidden");
  }

  if (req.method === "POST") {
    const msg = req.body?.entry?.[0]?.changes?.[0]?.value?.messages?.[0];
    const from = msg?.from;
    const buttonId = msg?.interactive?.button_reply?.id;
    const textBody = msg?.text?.body?.trim().toUpperCase();

    if (from && (buttonId?.startsWith("POST:") || textBody === "POST")) {
      const idsRaw = buttonId?.startsWith("POST:")
        ? buttonId.slice(5)
        : process.env.STAGED_VIDEO_IDS || "";
      const videoIds = idsRaw.split(",").map((s) => s.trim()).filter(Boolean);

      if (!videoIds.length) {
        await sendWhatsAppText(from, "No staged private Shorts found to publish.");
        return res.status(200).json({ ok: true });
      }

      const urls = await publishPrivateVideos(videoIds);
      await sendWhatsAppText(
        from,
        `Published ${urls.length} Short(s) publicly:\n${urls.join("\n")}`
      );
    }
    return res.status(200).json({ ok: true });
  }

  return res.status(405).send("Method Not Allowed");
}
