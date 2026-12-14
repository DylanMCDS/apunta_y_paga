type Fetch = typeof fetch;

const OWNER_PREFIXES = ["/negocio", "/cobrar", "/brujula", "/mesero"];

/**
 * Wrap fetch so a 401 from the owner app sends staff to /entrar.
 * Customer pages (/l/...), the login call itself and /entrar are never redirected.
 */
export function redirectOnUnauthorized(
  base: Fetch,
  pathname: () => string = () => window.location.pathname,
  assign: (url: string) => void = (url) => window.location.assign(url),
): Fetch {
  return (async (input: RequestInfo | URL, init?: RequestInit) => {
    const response = await base(input, init);
    if (response.status === 401) {
      const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
      const here = pathname();
      const inOwnerApp = OWNER_PREFIXES.some((p) => here === p || here.startsWith(`${p}/`));
      if (inOwnerApp && !url.includes("/auth/personal/login")) assign("/entrar");
    }
    return response;
  }) as Fetch;
}

let installed = false;

/** Idempotent: installed once when the acceso route module loads. */
export function installUnauthorizedRedirect(): void {
  if (installed || typeof window === "undefined") return;
  installed = true;
  window.fetch = redirectOnUnauthorized(window.fetch.bind(window));
}
