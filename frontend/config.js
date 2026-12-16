// Public browser configuration only. Never place credentials or private tokens here.
// Verify WhatsApp and Google Business Profile destinations before changing production values.
window.PORTAL_CONFIG = {
  brandName: "Jayalakshmi Silks",
  whatsappNumber: "919745064646",
  whatsappMessage: "Hello Jayalakshmi Silks Customer Care. I visited your showroom and would like to share feedback regarding my experience. Please assist me.",
  // Confirm this URL against the verified Google Business Profile before production.
  googleReviewUrl: "https://search.google.com/local/writereview?placeid=ChIJPQw44W8NCDsRAPEjEOutvs0",
  showrooms: {
    pvm: { name: "Palarivattom", responsePromise: "Our customer care team aims to review your concern and get back to you within 24 hours." },
    cok: { name: "Jayalakshmi Silks MG Road Kochi", responsePromise: "Our customer care team aims to review your concern and get back to you within 24 hours." },
    clt: { name: "Calicut", responsePromise: "Our customer care team aims to review your concern and get back to you within 24 hours." },
    mlr: { name: "Mangalore", responsePromise: "Our customer care team aims to review your concern and get back to you within 24 hours." },
    tcr: { name: "Thrissur", responsePromise: "Our customer care team aims to review your concern and get back to you within 24 hours." },
    tvm: { name: "Trivandrum", responsePromise: "Our customer care team aims to review your concern and get back to you within 24 hours." },
    // Legacy path fallbacks; the API directory resolves these to canonical short codes.
    palarivattom: { name: "Palarivattom", responsePromise: "Our customer care team aims to review your concern and get back to you within 24 hours." },
    calicut: { name: "Calicut", responsePromise: "Our customer care team aims to review your concern and get back to you within 24 hours." },
    mangalore: { name: "Mangalore", responsePromise: "Our customer care team aims to review your concern and get back to you within 24 hours." },
    thrissur: { name: "Thrissur", responsePromise: "Our customer care team aims to review your concern and get back to you within 24 hours." },
    trivandrum: { name: "Trivandrum", responsePromise: "Our customer care team aims to review your concern and get back to you within 24 hours." },
    "mg-road": { name: "MG Road Ernakulam", responsePromise: "Our customer care team aims to review your concern and get back to you within 24 hours." }
  }
};