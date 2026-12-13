import { headers } from "next/headers";

import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { MotionRoot } from "@/components/motion/motion-root";
import { publicEnv } from "@/config/env";
import { SITE } from "@/config/site";
import { Console } from "@/features/console/components/console";
import { HowItWorks } from "@/features/how-it-works/how-it-works";
import { RulesSection } from "@/features/how-it-works/rules-section";
import { Audiences } from "@/features/landing/audiences";
import { Hero } from "@/features/landing/hero";
import { Phrasings } from "@/features/landing/phrasings";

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
      <SiteHeader sections="home" />
      <main id="main">
        <Hero />
        <Phrasings />
        <Console apiUrl={publicEnv.apiUrl} />
        <HowItWorks />
        <Audiences />
        <RulesSection />
      </main>
      <SiteFooter />
      <MotionRoot smooth />
      <script
        type="application/ld+json"
        nonce={nonce}
        // JSON.stringify output with "<" escaped cannot close the script element.
        dangerouslySetInnerHTML={{ __html: JSON.stringify(JSON_LD).replace(/</g, "\\u003c") }}
      />
    </>
  );
}
