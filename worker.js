// Telegram webhook for @info_moorisa_bot refresh button.
// Secrets: BOT_TOKEN, GH_TOKEN (fine-grained PAT, Actions write on the repo)
const REPO = "villn34/info-moorisa-mail-bot";
const BUTTON = {
  inline_keyboard: [[{ text: "🔄 رفرش ایمیل", callback_data: "refresh" }]],
};

async function tg(env, method, payload) {
  const r = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return r.json();
}

export default {
  async fetch(request, env) {
    if (request.method !== "POST") return new Response("ok");
    let upd;
    try { upd = await request.json(); } catch { return new Response("ok"); }

    if (upd.callback_query?.data === "refresh") {
      const cq = upd.callback_query;
      await tg(env, "answerCallbackQuery", {
        callback_query_id: cq.id, text: "دارم ایمیل رو چک می‌کنم…",
      });
      const r = await fetch(
        `https://api.github.com/repos/${REPO}/actions/workflows/mail.yml/dispatches`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${env.GH_TOKEN}`,
            Accept: "application/vnd.github+json",
            "User-Agent": "info-moorisa-mail-bot",
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ ref: "main" }),
        });
      if (!r.ok) {
        await tg(env, "sendMessage", {
          chat_id: cq.message.chat.id,
          text: "رفرش نشد، یه بار دیگه بزن.",
          reply_markup: BUTTON,
        });
      }
    } else if (upd.message?.text?.startsWith("/start")) {
      await tg(env, "sendMessage", {
        chat_id: upd.message.chat.id,
        text: "📩 ایمیل‌های info@moorisa.cv همین‌جا میان.\nبرای چک فوری دکمهٔ رفرش رو بزن.",
        reply_markup: BUTTON,
      });
    }
    return new Response("ok");
  },
};
