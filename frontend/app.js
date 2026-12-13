(function () {
  const config = window.PORTAL_CONFIG || {};
  const params = new URLSearchParams(window.location.search);
  const pathParts = window.location.pathname.split("/").filter(Boolean);
  const showroomSlug = params.get("showroom") || pathParts[0] || "palarivattom";
  const showroom = (config.showrooms || {})[showroomSlug] || (config.showrooms || {}).palarivattom;
  const stars = Array.from(document.querySelectorAll(".star"));
  const hint = document.getElementById("rating-hint");
  const googleLink = document.getElementById("google-review");
  const whatsappLink = document.getElementById("whatsapp-support");
  let selectedRating = 0;

  document.getElementById("showroom-label").textContent = (showroom.name + " SHOWROOM").toUpperCase();
  document.getElementById("response-promise").textContent = showroom.responsePromise || "We value your feedback and will work to address your concerns.";
  googleLink.href = config.googleReviewUrl || "#";
  const waText = encodeURIComponent(config.whatsappMessage || "Hello, I would like to share feedback about my visit.");
  whatsappLink.href = "https://wa.me/" + config.whatsappNumber + "?text=" + waText;

  const attribution = {
    showroom: showroomSlug,
    source: params.get("source") || "direct",
    campaign: params.get("campaign") || "",
    qr: params.get("qr") || ""
  };

  function track(eventName, extra) {
    const event = Object.assign({
      event: eventName,
      occurredAt: new Date().toISOString(),
      page: window.location.pathname,
      attribution: attribution
    }, extra || {});
    // Prototype mode: retain events locally until the analytics API is deployed.
    try {
      const key = "jspl_customer_experience_events";
      const events = JSON.parse(localStorage.getItem(key) || "[]");
      events.push(event);
      localStorage.setItem(key, JSON.stringify(events.slice(-500)));
    } catch (_) { /* Storage may be unavailable; page interactions still work. */ }
    window.dispatchEvent(new CustomEvent("customer-portal-event", { detail: event }));
  }

  track("page_view");

  stars.forEach(function (button) {
    button.addEventListener("click", function () {
      selectedRating = Number(button.dataset.rating);
      stars.forEach(function (star) {
        const active = Number(star.dataset.rating) <= selectedRating;
        star.classList.toggle("is-selected", active);
        star.setAttribute("aria-pressed", String(Number(star.dataset.rating) === selectedRating));
      });
      const labels = ["", "Poor", "Could be better", "Good", "Very good", "Excellent"];
      hint.textContent = labels[selectedRating] + " — thank you for sharing.";
      track("rating_selected", { rating: selectedRating });
    });
  });

  googleLink.addEventListener("click", function () {
    track("google_review_click", { ratingAtClick: selectedRating || null });
  });
  whatsappLink.addEventListener("click", function () {
    track("whatsapp_support_click", { ratingAtClick: selectedRating || null });
  });
})();