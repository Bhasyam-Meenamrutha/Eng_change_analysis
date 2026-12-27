import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import RagChatDrawer from "../src/components/RagChatDrawer";
import * as chatApi from "../src/services/chatApi";

vi.mock("../src/services/chatApi");

describe("RagChatDrawer", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    chatApi.listConversations.mockResolvedValue([]);
  });

  it("renders diff card with Apply button only for design_engineer", async () => {
    chatApi.sendChatMessage.mockResolvedValue({
      conversation_id: "c1",
      session_id: "s1",
      message_id: "m1",
      answer: "Proposed change ready.",
      mode: "ecr_assist",
      citations: [
        {
          document_id: "seed-ecr-001",
          filename: "sample_ecr_front_splitter.md",
          folder_prefix: "ecr",
          location_label: "section 1",
          excerpt: "Extend splitter from 45mm to 60mm",
          score: 0.9,
        },
      ],
      suggested_ecr_patch: {
        target_document_id: "seed-ecr-001",
        section: "Proposed Change",
        before: "45mm",
        after: "60mm",
        rationale: "Track package aero load",
      },
    });

    const { rerender } = render(
      <RagChatDrawer open onClose={() => {}} userRole="design_engineer" />
    );

    fireEvent.change(screen.getByLabelText("Chat message input"), {
      target: { value: "Change from 45mm to 60mm" },
    });
    fireEvent.click(screen.getByRole("button", { name: /send message/i }));

    expect(await screen.findByText(/Proposed ECR Edit/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /apply to draft ecr/i })).toBeInTheDocument();
    expect(screen.getByText(/sample_ecr_front_splitter\.md/i)).toBeInTheDocument();

    // Verify engineering_manager does NOT get Apply button on diff card
    rerender(<RagChatDrawer open onClose={() => {}} userRole="engineering_manager" />);
    expect(screen.queryByRole("button", { name: /apply to draft ecr/i })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /copy suggestion/i })).toBeInTheDocument();
  });
});
