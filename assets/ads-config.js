/* Google AdSense settings for Super Pack Center.
   Ads stay OFF until you fill in a real publisher ID and slot IDs from your AdSense account and set enabled: true.
   - client: your publisher ID, looks like "ca-pub-" followed by 16 digits (AdSense > Account > Account information).
   - slots: ad unit IDs (AdSense > Ads > By ad unit > Display ads). Leave a slot empty to keep that position off.
   - requireConsent: ads load only after the visitor accepts cookies in the site banner.
   - nonPersonalized: requests non-personalized ads (recommended because the audience includes children).
   Ads are never placed inside the coloring tool. Positions used: home, library, category, single. */
window.SPC_ADS = {
  enabled: false,
  client: "",
  requireConsent: true,
  nonPersonalized: true,
  slots: { home: "", library: "", category: "", single: "" }
};
