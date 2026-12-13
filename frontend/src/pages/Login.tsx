import { Bot, Lock, Mail } from "lucide-react";
import { useState } from "react";
import type { FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { login } from "../api/client";

function Login() {
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (
    event: FormEvent<HTMLFormElement>,
  ) => {
    event.preventDefault();

    setError("");
    setLoading(true);

    try {
      const data = await login(
        email,
        password,
      );

      localStorage.setItem(
        "access_token",
        data.access_token,
      );

      navigate("/chat");
    } catch (error) {
      if (error instanceof Error) {
        setError(error.message);
      } else {
        setError(
          "Unable to sign in. Please try again.",
        );
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#0b0f14] px-4 text-gray-100">
      <div className="w-full max-w-md">

        <div className="mb-8 text-center">
          <div className="mx-auto mb-5 flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-600">
            <Bot size={28} />
          </div>

          <h1 className="text-2xl font-semibold">
            Enterprise AI Copilot
          </h1>

          <p className="mt-2 text-sm text-gray-500">
            Sign in to your organization's knowledge assistant
          </p>
        </div>

        <div className="rounded-2xl border border-gray-800 bg-[#0f141b] p-6 shadow-xl">

          <h2 className="text-lg font-semibold">
            Welcome back
          </h2>

          <p className="mt-1 text-sm text-gray-500">
            Enter your credentials to continue.
          </p>

          {error && (
            <div className="mt-5 rounded-lg border border-red-900 bg-red-950/40 px-4 py-3 text-sm text-red-400">
              {error}
            </div>
          )}

          <form
            onSubmit={handleSubmit}
            className="mt-6 space-y-5"
          >

            <div>
              <label
                htmlFor="email"
                className="mb-2 block text-sm font-medium"
              >
                Email
              </label>

              <div className="relative">
                <Mail
                  size={18}
                  className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500"
                />

                <input
                  id="email"
                  type="email"
                  value={email}
                  onChange={(event) =>
                    setEmail(event.target.value)
                  }
                  placeholder="you@company.com"
                  autoComplete="email"
                  required
                  disabled={loading}
                  className="
                    w-full rounded-lg
                    border border-gray-700
                    bg-[#111720]
                    py-3 pl-10 pr-3
                    text-sm text-gray-100
                    outline-none
                    transition
                    placeholder:text-gray-600
                    focus:border-indigo-500
                    focus:ring-1
                    focus:ring-indigo-500
                    disabled:cursor-not-allowed
                    disabled:opacity-50
                  "
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="password"
                className="mb-2 block text-sm font-medium"
              >
                Password
              </label>

              <div className="relative">
                <Lock
                  size={18}
                  className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500"
                />

                <input
                  id="password"
                  type="password"
                  value={password}
                  onChange={(event) =>
                    setPassword(event.target.value)
                  }
                  placeholder="Enter your password"
                  autoComplete="current-password"
                  required
                  disabled={loading}
                  className="
                    w-full rounded-lg
                    border border-gray-700
                    bg-[#111720]
                    py-3 pl-10 pr-3
                    text-sm text-gray-100
                    outline-none
                    transition
                    placeholder:text-gray-600
                    focus:border-indigo-500
                    focus:ring-1
                    focus:ring-indigo-500
                    disabled:cursor-not-allowed
                    disabled:opacity-50
                  "
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="
                w-full rounded-lg
                bg-indigo-600
                py-3
                text-sm font-semibold
                transition
                hover:bg-indigo-500
                disabled:cursor-not-allowed
                disabled:opacity-50
                focus:outline-none
                focus:ring-2
                focus:ring-indigo-500
                focus:ring-offset-2
                focus:ring-offset-[#0f141b]
              "
            >
              {loading
                ? "Signing in..."
                : "Sign in"}
            </button>

          </form>
        </div>

        <p className="mt-6 text-center text-xs text-gray-600">
          Enterprise AI Copilot
        </p>

      </div>
    </div>
  );
}

export default Login;