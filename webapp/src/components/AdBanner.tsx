import { useState } from "react";
import { stringsFor } from "../i18n";
import { getTelegramWebApp } from "../telegram";
import type { Ad } from "../types";

// Ad slot banner. Renders nothing when the slot has no ad (slot off).
export function AdBanner({ ad, uiLang }: { ad: Ad | undefined; uiLang: string | null }) {
  const [failedImage, setFailedImage] = useState<string | null>(null);
  if (!ad) return null;

  const imageFailed = ad.image_url !== null && failedImage === ad.image_url;
  if (!ad.text && imageFailed) return null;

  const content = (
    <>
      <span className="ad-banner__label" data-testid="ad-label">
        {stringsFor(uiLang).adLabel}
      </span>
      {ad.image_url && !imageFailed && (
        <img
          className="ad-banner__image"
          src={ad.image_url}
          alt={ad.text ?? ""}
          onError={() => setFailedImage(ad.image_url)}
        />
      )}
      {ad.text && <span className="ad-banner__text">{ad.text}</span>}
    </>
  );

  const link = ad.link_url;
  if (!link) {
    return (
      <div className="ad-banner" data-testid="ad-banner">
        {content}
      </div>
    );
  }
  return (
    <button
      type="button"
      className="ad-banner ad-banner--link"
      data-testid="ad-banner"
      onClick={() => {
        const webApp = getTelegramWebApp();
        if (webApp?.openLink) webApp.openLink(link);
        else window.open(link, "_blank", "noopener");
      }}
    >
      {content}
    </button>
  );
}
