import { headers } from "next/headers";

import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { publicEnv } from "@/config/env";
import { SITE } from "@/config/site";
import { Console } from "@/features/console/components/console";
import { HowItWorks } from "@/features/how-it-works/how-it-works";

const JSON_LD = {
  "@context": "https://schema.org",
  "@type": "WebApplication",
  name: SITE.name,
  description: SITE.description,
  url: publicEnv.siteUrl,
  applicationCategory: "BusinessApplication",
  operatingSystem: "Any",
  isAccessibleForFree: true,
  license: "https://opensource.org/licenses/MIT",
  inLanguage: ["en", "ur-Latn"],
};

export default async function HomePage() {
  const nonce = (await headers()).get("x-nonce") ?? undefined;
  return (
    <>
      <SiteHeader />
      <main id="main">
        <Console apiUrl={publicEnv.apiUrl} />
        <HowItWorks />
      </main>
      <SiteFooter />
      <script
        type="application/ld+json"
        nonce={nonce}
        // JSON.stringify output with "<" escaped cannot close the script element.
        dangerouslySetInnerHTML={{ __html: JSON.stringify(JSON_LD).replace(/</g, "\\u003c") }}
      />
    </>
  );
}
