import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "@/shared/api/errors";

import { LoginForm } from "./LoginForm";

function setup(onSubmit = vi.fn().mockResolvedValue(undefined)) {
  render(<LoginForm onSubmit={onSubmit} />);
  return {
    onSubmit,
    user: userEvent.setup(),
    email: screen.getByLabelText("Email"),
    password: screen.getByLabelText("Password"),
    submit: screen.getByRole("button", { name: "Sign in" }),
  };
}

function apiError(type: string, status: number, retryAfterSeconds?: number) {
  return new ApiError({ type, title: "Title from the API", status }, retryAfterSeconds);
}

describe("LoginForm", () => {
  it("submits the trimmed email and the unchanged password", async () => {
    const { onSubmit, user, email, password, submit } = setup();

    await user.type(email, " jane@example.com ");
    await user.type(password, " secret ");
    await user.click(submit);

    expect(onSubmit).toHaveBeenCalledExactlyOnceWith({
      email: "jane@example.com",
      password: " secret ",
    });
  });

  it("shows field errors linked to their inputs and does not submit", async () => {
    const { onSubmit, user, email, password, submit } = setup();

    await user.type(email, "jane");
    await user.click(submit);

    expect(email).toBeInvalid();
    expect(email).toHaveAccessibleDescription("Enter a valid email address");
    expect(password).toHaveAccessibleDescription("Enter your password");
    expect(email).toHaveFocus();
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("blocks a second submit while the first one is pending", async () => {
    const { promise, resolve } = Promise.withResolvers<undefined>();
    const { onSubmit, user, email, password, submit } = setup(vi.fn().mockReturnValue(promise));

    await user.type(email, "jane@example.com");
    await user.type(password, "secret{Enter}");
    expect(submit).toBeDisabled();
    await user.type(password, "{Enter}");

    resolve(undefined);
    await waitFor(() => {
      expect(submit).toBeEnabled();
    });
    expect(onSubmit).toHaveBeenCalledOnce();
  });

  it.each([
    [
      "wrong credentials",
      apiError("urn:problem:invalid-credentials", 401),
      "Invalid email or password.",
    ],
    [
      "a short rate limit",
      apiError("urn:problem:too-many-requests", 429, 30),
      "Too many login attempts. Try again in a minute.",
    ],
    [
      "a long rate limit",
      apiError("urn:problem:too-many-requests", 429, 601),
      "Too many login attempts. Try again in 11 minutes.",
    ],
    [
      "a network failure",
      new TypeError("Failed to fetch"),
      "Signing in failed. Check your connection and try again.",
    ],
  ])("explains %s and lets the user retry", async (_, error, message) => {
    const { user, email, password, submit } = setup(vi.fn().mockRejectedValue(error));

    await user.type(email, "jane@example.com");
    await user.type(password, "secret");
    await user.click(submit);

    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(password).toHaveFocus();
    expect(submit).toBeEnabled();
  });
});
