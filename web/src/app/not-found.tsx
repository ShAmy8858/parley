import Link from "next/link";

import { ProsePage } from "@/components/layout/prose-page";

export default function NotFound() {
  return (
    <ProsePage title="There is no page here">
      <p>The address may be mistyped, or the page has moved. The demo is on the home page.</p>
      <p>
        <Link href="/">Go to the demo</Link>
      </p>
    </ProsePage>
  );
}
