(function () {
  const config = window.PORTAL_CONFIG || {};
  fetch("/api/branding").then(r => r.ok ? r.json() : null).then(brand => {
    if (!brand) return;
    const mark = document.querySelector(".brand-mark");
    if (mark && brand.logo_url) {
      mark.textContent = "";
      const logo = document.createElement("img");
      logo.src = brand.logo_url + "?v=" + Date.now();
      logo.alt = "Jayalakshmi Silks";
      logo.style.cssText = "max-width:100%;max-height:100%;object-fit:contain";
      mark.appendChild(logo);
    }
    if (brand.favicon_url) {
      let icon = document.querySelector('link[rel="icon"]');
      if (!icon) { icon = document.createElement("link"); icon.rel = "icon"; document.head.appendChild(icon); }
      icon.href = brand.favicon_url + "?v=" + Date.now();
    }
  }).catch(() => {});
  const params = new URLSearchParams(location.search);
  const requestedSlug = params.get("showroom") || location.pathname.split("/").filter(Boolean)[0] || "pvm";
  const slug = requestedSlug === "palarivattom" ? "pvm" : requestedSlug;
  let showroom = (config.showrooms || {})[slug] || config.showrooms.palarivattom;
  let reviewUrl = "#";
  const attribution = { showroom: slug, source: params.get("source") || "direct", campaign: params.get("campaign") || "", qr: params.get("qr") || "" };
  let rating = null;
  const stars = [...document.querySelectorAll(".star")];
  const hint = document.getElementById("rating-hint");
  const status = document.getElementById("form-status");
  async function resolveShowroom() {
    try {
      const response = await fetch("/api/showrooms");
      if (response.ok) {
        const data = await response.json();
        const found = (data.showrooms || []).find(item => item.slug === slug);
        const alias = (data.aliases || []).find(item => item.slug === slug);
        if (found) showroom = { name: found.name, responsePromise: found.response_promise, businessId: found.business_id };
        else if (alias) {
          showroom = { name: alias.name, responsePromise: alias.response_promise, businessId: alias.business_id };
          attribution.showroom = alias.canonical_slug;
        }
      }
    } catch (e) { console.warn("Showroom directory unavailable; using local defaults.", e); }
    document.getElementById("showroom-label").textContent = showroom.name.toUpperCase() + " SHOWROOM";
    document.getElementById("response-promise").textContent = showroom.responsePromise;
    reviewUrl = showroom.businessId ? "https://search.google.com/local/writereview?placeid=" + encodeURIComponent(showroom.businessId) : "#";
    google.href = reviewUrl;
    google.setAttribute("aria-disabled", String(reviewUrl === "#"));
  }
  resolveShowroom();
  const google = document.getElementById("google-review");
  const whatsapp = document.getElementById("whatsapp-support");
  google.href = "#";
  whatsapp.href = "https://wa.me/" + config.whatsappNumber + "?text=" + encodeURIComponent(config.whatsappMessage || "Hello, I would like to share feedback.");

  async function track(event, extra = {}) {
    try {
      await fetch("/api/events", { method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({event, ...attribution, ...extra}) });
    } catch (e) { console.warn("Analytics event could not be recorded", e); }
  }
  track("page_view");
  stars.forEach(button => button.addEventListener("click", () => {
    rating = Number(button.dataset.rating);
    stars.forEach(star => { const active = Number(star.dataset.rating) <= rating; star.classList.toggle("is-selected", active); star.setAttribute("aria-pressed", String(Number(star.dataset.rating) === rating)); });
    hint.textContent = ["","Poor","Could be better","Good","Very good","Excellent"][rating] + " — thank you for sharing.";
    track("rating_selected", {rating});
    if (rating < 4) {
      const message = [
        "Hello Jayalakshmi Silks Customer Care,",
        "I would like assistance regarding my showroom visit.",
        "Showroom: " + showroom.name,
        "My rating: " + rating + "/5 stars",
        "Please hear my feedback and help resolve my concern."
      ].join("\n");
      const supportUrl = "https://wa.me/" + config.whatsappNumber + "?text=" + encodeURIComponent(message);
      window.open(supportUrl, "_blank", "noopener,noreferrer");
      hint.textContent = "We’re sorry your experience fell short. Customer Care is opening on WhatsApp to assist you.";
    } else {
      if (reviewUrl !== "#") {
        window.open(reviewUrl, "_blank", "noopener,noreferrer");
        hint.textContent = "Thank you for your rating. Google Reviews is opening so you can share your experience.";
      } else {
        hint.textContent = "Google Reviews is not configured for this showroom yet. Please contact Customer Care.";
      }
    }
  }));
  google.addEventListener("click", () => track("google_review_click", {rating}));
  whatsapp.addEventListener("click", () => track("whatsapp_support_click", {rating}));

  const feedbackForm = document.getElementById("feedback-form");
  const ratingOverlay = document.getElementById("rating-overlay");
  const overlayStars = [...document.querySelectorAll(".overlay-star")];
  let allowUnratedSubmit = false;
  overlayStars.forEach(button => button.addEventListener("click", () => {
    rating = Number(button.dataset.rating);
    stars.forEach(star => {
      const active = Number(star.dataset.rating) <= rating;
      star.classList.toggle("is-selected", active);
      star.setAttribute("aria-pressed", String(Number(star.dataset.rating) === rating));
    });
    hint.textContent = ["","Poor","Could be better","Good","Very good","Excellent"][rating] + " — thank you for sharing.";
    track("rating_selected", {rating, source:"submit_prompt"});
    ratingOverlay.hidden = true;
    feedbackForm.requestSubmit();
  }));
  document.getElementById("continue-without-rating").addEventListener("click", () => {
    allowUnratedSubmit = true;
    ratingOverlay.hidden = true;
    feedbackForm.requestSubmit();
  });
  document.getElementById("close-rating-overlay").addEventListener("click", () => {
    ratingOverlay.hidden = true;
  });
  document.getElementById("feedback-form").addEventListener("submit", async event => {
    event.preventDefault();
    const message = document.getElementById("feedback-message").value.trim();
    const phone = document.getElementById("customer-phone").value.trim();
    const phoneDigits = phone.replace(/\\D/g, "");
    if (phoneDigits.length < 7 || phoneDigits.length > 15) {
      status.textContent = "Please enter a valid phone number so our Customer Care team can contact you.";
      document.getElementById("customer-phone").focus();
      return;
    }
    if (message.length < 5) return;
    if (rating === null && !allowUnratedSubmit) {
      ratingOverlay.hidden = false;
      document.getElementById("overlay-star-1").focus();
      return;
    }
    allowUnratedSubmit = false;
    status.textContent = "Submitting…";
    const body = {showroom:slug, rating, message,
      customer_name:document.getElementById("customer-name").value.trim(),
      phone};
    try {
      const response = await fetch("/api/feedback", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Submission failed");
      document.getElementById("success-reference").textContent = data.reference;
      document.getElementById("success-showroom").textContent = data.showroom_name || showroom.name;
      document.querySelector(".hero").hidden = true;
      document.querySelector(".promise").hidden = true;
      document.querySelector(".feedback-form").hidden = true;
      document.getElementById("success-screen").hidden = false;
      window.scrollTo({top: 0, behavior: "smooth"});
      event.target.reset();
    } catch (error) { status.textContent = "We could not submit your feedback. Please try again or contact us on WhatsApp."; }
  });
})();