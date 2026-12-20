import { z } from "zod";

export const loginSchema = z.object({
  email: z
    .string()
    .trim()
    .min(1, "Enter your email address")
    // Only catches typos. A stricter rule here could lock out an address the API accepts.
    .regex(/^\S+@\S+$/, "Enter a valid email address"),
  password: z
    .string()
    .min(1, "Enter your password")
    .max(256, "Password must be at most 256 characters"),
});
