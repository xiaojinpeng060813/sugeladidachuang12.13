import { defineStore } from "pinia";
import { request } from "../api/client";
export const useSession = defineStore("session", {
  state: () => ({
    status: "连接中",
    goal: "",
    question: "",
    steps: "",
    answer: "",
    reason: "",
    difficulty: "",
    formula: "",
  }),
  getters: {
    hasDraft: (state) =>
      Boolean(
        state.answer ||
        state.reason ||
        state.difficulty ||
        state.question ||
        state.steps ||
        state.formula,
      ),
  },
  actions: {
    clearDraft() {
      this.answer =
        this.reason =
        this.difficulty =
        this.question =
        this.steps =
        this.formula =
          "";
    },
    async check() {
      this.status = "连接中";
      try {
        const result = await request<{ status: string }>("/health");
        this.status = result.status === "ok" ? "服务在线" : "连接失败";
      } catch {
        this.status = "连接失败";
      }
    },
  },
});
