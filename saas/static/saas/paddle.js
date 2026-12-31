// Paddle opens the server-bound _ptxn automatically. Browser events never grant a plan.
(function () {
  "use strict";
  const token = document.currentScript.dataset.token;
  const back = document.getElementById("return");
  const help = document.getElementById("unavailable");
  if (!window.Paddle || !/^test_[A-Za-z0-9_-]{12,100}$/.test(token)) return;
  window.Paddle.Environment.set("sandbox");
  window.Paddle.Initialize({
    token,
    checkout: {settings: {displayMode: "overlay", showAddDiscounts: true, successUrl: back.href}},
    eventCallback(event) {
      if (event.name === "checkout.loaded") help.hidden = true;
      if (event.name === "checkout.closed" || event.name === "checkout.error") help.hidden = false;
    }
  });
})();
