// Egern adapter by huangkouping. Filtering logic below is from xingjiu29/Freshippo.
export default async function (ctx) {
  const originalBody = await ctx.response.text();
  const request = { url: ctx.request.url.toLowerCase() };
  const response = { body: originalBody };
  const options = {
    mine_hide_member_card: ctx.env.mine_hide_member_card,
    mine_hide_toolbar: ctx.env.mine_hide_toolbar,
  };
  let result;
  try {
    runUpstream(request, response, options, (value) => { result = value; });
  } catch (error) {
    console.log("HEMA_XINGJIU29 pass-through: " + error.message);
    return;
  }
  if (typeof result?.body === "string") return { body: result.body };
}

function runUpstream($request, $response, $argument, $done) {
// UPSTREAM_SCRIPT
}
