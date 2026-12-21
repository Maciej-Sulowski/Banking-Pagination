import { z } from "zod";

// Zod would try to speed up validation with eval. The content security policy blocks it, and
// every page load would report a violation. Must run before any schema is created.
z.config({ jitless: true });
