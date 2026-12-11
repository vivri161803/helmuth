import type { MouseEvent, ReactNode } from 'react';
import * as bridge from '@forge/bridge';

type SourceLinkProps = {
  url: string;
  className?: string;
  children: ReactNode;
};

const HAS_SCHEME = /^[a-z][a-z0-9+.-]*:/i;
const BARE_HOST = /^[\w-]+(\.[\w-]+)+(\/|$)/;

export function forgeTarget(url: string): string {
  if (url.startsWith('/') || HAS_SCHEME.test(url)) return url;
  if (BARE_HOST.test(url)) return `https://${url}`;
  return url;
}

function openThroughForge(url: string): Promise<void> | null {
  try {
    return bridge.router.open(url);
  } catch {
    return null;
  }
}

export function SourceLink({ url, className, children }: SourceLinkProps) {
  const handleClick = (event: MouseEvent<HTMLAnchorElement>) => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey) return;
    const opening = openThroughForge(forgeTarget(url));
    if (!opening) return;
    event.preventDefault();
    opening.catch(() => undefined);
  };

  return (
    <a
      className={className}
      href={forgeTarget(url)}
      target="_blank"
      rel="noreferrer"
      onClick={handleClick}
      style={{ overflowWrap: 'anywhere', wordBreak: 'break-word' }}
    >
      {children}
    </a>
  );
}
