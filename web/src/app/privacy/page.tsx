import type { Metadata } from "next";
import Link from "next/link";

import { ProsePage } from "@/components/layout/prose-page";
import { publicEnv } from "@/config/env";

export const metadata: Metadata = {
  title: "Privacy",
  description: "What the Parley demo stores, who else sees it, and for how long.",
  alternates: { canonical: "/privacy" },
};

export default function PrivacyPage() {
  return (
    <ProsePage title="Privacy">
      <p>
        This is a demo. Roshni Solar does not exist and nobody will call you, so please{" "}
        <strong>use made-up details</strong>, not your real name or number.
      </p>

      <h2>What Parley keeps</h2>
      <p>
        Each message you send, the details read from it, the estimate and the score are stored in Parley&apos;s
        database. They are deleted after 30 days. A conversation whose record has not yet reached the CRM is kept
        until it does.
      </p>

      <h2>Who else sees it</h2>
      <p>
        To read your message and write the reply, its text is sent to a language model run by Groq, or by Google
        (Gemini) when Groq is unavailable. Both are used on their free tiers, whose terms can let the provider
        keep or review what is sent, which is one more reason to use made-up details here. When you confirm
        your details, the record and the transcript are
        written to the demo business&apos;s CRM. When a lead is hot, or asks for a person, a short summary with
        the name and number is posted to the business&apos;s Slack or Discord channel.
      </p>

      <h2>In your browser</h2>
      <p>
        The page keeps the conversation&apos;s id and an access key in your browser&apos;s session storage so a
        reload does not lose the chat. Closing the tab clears it. There are no cookies, no analytics and no
        third-party scripts.
      </p>

      <h2>Your address</h2>
      <p>
        Your IP address is used for a minute at a time to limit how fast messages can be sent. Parley does not
        store it with the conversation or write it to its logs. The hosting providers, Vercel and Render, keep
        their own request logs.
      </p>

      <h2>On Telegram</h2>
      <p>
        The Telegram bot receives your messages and your chat id, and, only if you tap the button, your number.
        Telegram&apos;s own privacy policy applies to the app itself.
      </p>

      <h2>Questions</h2>
      <p>
        Open an issue on <a href={publicEnv.repoUrl}>the project&apos;s GitHub page</a>, or go back to{" "}
        <Link href="/">the demo</Link>.
      </p>
    </ProsePage>
  );
}
