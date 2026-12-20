/**
 * Return the page to open after signing in.
 *
 * The value comes from the URL, so anyone can put it into a link. Only paths within the
 * application are allowed: otherwise a link to our login page could end on a phishing site.
 */
export function getRedirectTarget(redirect: string | undefined) {
  if (!redirect?.startsWith("/")) {
    return "/";
  }
  // The URL parser applies the browser's own rules, under which "//host" and "/\host"
  // point to another site.
  const url = URL.parse(redirect, window.location.origin);
  // Resolving dot segments can also produce such a path: "/.//host" becomes "//host".
  if (url?.origin !== window.location.origin || url.pathname.startsWith("//")) {
    return "/";
  }
  return url.pathname + url.search + url.hash;
}
