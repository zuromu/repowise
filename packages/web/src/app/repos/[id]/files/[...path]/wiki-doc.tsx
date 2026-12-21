"use client";

import { WikiMarkdown } from "@repowise-dev/ui/wiki";
import { usePages } from "@/lib/hooks/use-pages";
import { pageHref } from "@/lib/utils/page-href";

export function FileWikiDoc({ repoId, content }: { repoId: string; content: string }) {
  const { pages } = usePages(repoId);
  return (
    <WikiMarkdown
      content={content}
      pages={pages}
      buildHref={(pageId) => pageHref(repoId, pageId)}
    />
  );
}
