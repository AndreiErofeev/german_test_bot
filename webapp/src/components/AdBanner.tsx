// Dashboard-bottom ad placeholder (design §6). Renders nothing while
// ads_enabled is false (backend.core.config.Settings.ads_enabled, issue #9);
// the creative itself is wired later, only the flag flip is needed then.

export function AdBanner({ adsEnabled }: { adsEnabled: boolean }) {
  if (!adsEnabled) return null;

  return (
    <div className="ad-banner" data-testid="ad-banner">
      <span className="ad-banner__placeholder">Sponsored</span>
    </div>
  );
}
