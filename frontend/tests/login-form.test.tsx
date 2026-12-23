import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { LoginForm } from "@/features/auth/components/login-form";

const replace = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace }),
  useSearchParams: () => new URLSearchParams("next=//evil.example.com"),
}));

function Wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

const me = {
  user: {
    id: "u1",
    employee_code: "E-1",
    email: "emp@example.com",
    first_name: "a",
    last_name: "b",
    display_name: "a b",
    department: null,
    job_title: null,
    phone_work: null,
    employment_status: "ACTIVE",
    is_active: true,
    roles: [{ id: "r1", code: "EMPLOYEE", name: "พนักงาน" }],
    last_login_at: null,
    created_at: "2026-11-11T00:00:00Z",
    updated_at: "2026-11-11T00:00:00Z",
  },
  permissions: ["documents:read"],
};

/** The form also asks whether the demo is open; answer that apart from the call under test. */
function stubApi(reply: () => Response, demo = false) {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) =>
    Promise.resolve(
      String(input).endsWith("/auth/demo") && (init?.method ?? "GET") === "GET"
        ? new Response(JSON.stringify({ enabled: demo }), { status: 200 })
        : reply(),
    ),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("LoginForm", () => {
  it("validates input in Thai before calling the API", async () => {
    const fetchMock = stubApi(() => new Response("{}", { status: 500 }));
    render(<LoginForm />, { wrapper: Wrapper });
    await userEvent.click(screen.getByRole("button", { name: "เข้าสู่ระบบ" }));
    expect(await screen.findByText("กรุณากรอกอีเมล")).toBeInTheDocument();
    expect(screen.getByText("กรุณากรอกรหัสผ่าน")).toBeInTheDocument();
    expect(fetchMock.mock.calls.filter((c) => c[1]?.method === "POST")).toHaveLength(0);
    expect(screen.queryByRole("button", { name: /ทดลองใช้งาน/ })).not.toBeInTheDocument();
  });

  it("shows the backend error message on failure", async () => {
    stubApi(
      () =>
        new Response(
          JSON.stringify({
            error: { code: "unauthenticated", message: "อีเมลหรือรหัสผ่านไม่ถูกต้อง", details: [] },
          }),
          { status: 401 },
        ),
    );
    render(<LoginForm />, { wrapper: Wrapper });
    await userEvent.type(screen.getByLabelText("อีเมล"), "emp@example.com");
    await userEvent.type(screen.getByLabelText("รหัสผ่าน"), "wrong-password");
    await userEvent.click(screen.getByRole("button", { name: "เข้าสู่ระบบ" }));
    expect(await screen.findByText("อีเมลหรือรหัสผ่านไม่ถูกต้อง")).toBeInTheDocument();
  });

  it("signs in and ignores an unsafe ?next= redirect", async () => {
    stubApi(() => new Response(JSON.stringify(me), { status: 200 }));
    render(<LoginForm />, { wrapper: Wrapper });
    await userEvent.type(screen.getByLabelText("อีเมล"), "emp@example.com");
    await userEvent.type(screen.getByLabelText("รหัสผ่าน"), "Correct-Password-1");
    await userEvent.click(screen.getByRole("button", { name: "เข้าสู่ระบบ" }));
    await vi.waitFor(() => expect(replace).toHaveBeenCalledWith("/dashboard"));
  });

  it("enters the demo with one click and no password", async () => {
    replace.mockClear();
    const fetchMock = stubApi(() => new Response(JSON.stringify(me), { status: 200 }), true);
    render(<LoginForm />, { wrapper: Wrapper });
    await userEvent.click(await screen.findByRole("button", { name: /ทดลองใช้งาน/ }));
    await vi.waitFor(() => expect(replace).toHaveBeenCalledWith("/dashboard"));
    const post = fetchMock.mock.calls.find((c) => c[1]?.method === "POST");
    expect(String(post?.[0])).toContain("/auth/demo");
  });
});
