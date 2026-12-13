import {
  House,
  Sparkles,
  BookOpen,
  Layers,
  PenLine,
  ChartNoAxesCombined,
  Compass,
  Network,
  BookX,
  MessagesSquare,
  History,
  ClipboardList,
  Settings,
  CircleHelp,
  LogIn,
  UserPlus,
  LayoutDashboard,
  Users,
  Shield,
  Library,
  BookText,
  ListChecks,
  ClipboardCheck,
  Database,
  MessageCircle,
  Lightbulb,
  SlidersHorizontal,
  ChartColumn,
  FlaskConical,
  Download,
  Cpu,
  Activity,
  ScrollText,
  type LucideIcon,
} from "@lucide/vue";
type Entry = [string, string, LucideIcon, number, string];
const student: Record<string, Entry[]> = {
  学习空间: [
    ["/", "学习首页", House, 5, "学习任务与近期动态"],
    ["/chat", "AI 智能学伴", Sparkles, 2, "数学问题与解题思路"],
    ["/courses", "课程知识", BookOpen, 2, "按课程浏览知识点与教学资料"],
    ["/chapters", "章节学习", Layers, 2, "按章节查看学习内容和进度"],
    ["/practice", "独立练习", PenLine, 4, "独立解题，验证对知识点的理解"],
  ],
  学习成长: [
    [
      "/profile",
      "个人学习画像",
      ChartNoAxesCombined,
      5,
      "从学习证据了解知识掌握情况",
    ],
    ["/recommend", "学习推荐", Compass, 5, "根据学习证据安排下一步复习"],
    ["/graph", "知识图谱", Network, 3, "探索知识点之间的先修与关联关系"],
    ["/mistakes", "错题本", BookX, 4, "回顾解题错误和订正过程"],
  ],
  学习记录与任务: [
    ["/history", "历史对话", MessagesSquare, 2, "查看之前的问题和多轮对话"],
    ["/records", "学习记录", History, 5, "查看近期学习活动与未完成的任务"],
    ["/tasks", "实验任务", ClipboardList, 6, "查看已分配的实验任务与测验"],
  ],
  个人中心: [
    ["/settings", "个人设置", Settings, 2, "管理账号信息和学习偏好"],
    ["/help", "帮助与反馈", CircleHelp, 7, "使用说明与问题反馈"],
    ["/login", "登录", LogIn, 2, "使用学习账号登录"],
    ["/register", "注册", UserPlus, 2, "创建学习账号"],
  ],
};
const admin: Record<string, Entry[]> = {
  工作空间: [
    ["/admin", "管理工作台", LayoutDashboard, 2, "汇总各模块待处理事项"],
  ],
  账号与权限: [
    ["/admin/users", "用户管理", Users, 2, "维护用户账号与启用状态"],
    ["/admin/roles", "角色管理", Shield, 2, "维护角色与权限范围"],
  ],
  课程与知识: [
    ["/admin/courses", "课程管理", Library, 2, "维护课程和章节结构"],
    ["/admin/books", "教材管理", BookText, 3, "管理教材文件与解析进度"],
    ["/admin/entries", "知识条目管理", ListChecks, 3, "维护定义、定理与出处"],
    ["/admin/review", "知识审核", ClipboardCheck, 3, "核对抽取内容与教材原文"],
    ["/admin/graph", "知识图谱管理", Network, 3, "维护节点和先修关系"],
    ["/admin/questions", "题库管理", Database, 2, "维护题目与知识点关联"],
  ],
  教学策略: [
    ["/admin/cases", "对话案例管理", MessageCircle, 4, "整理教学对话案例"],
    ["/admin/hints", "提示策略管理", Lightbulb, 4, "维护提问与分级提示规则"],
    [
      "/admin/profile",
      "学习画像规则管理",
      SlidersHorizontal,
      5,
      "配置学习证据与掌握状态规则",
    ],
    ["/admin/recommend", "推荐策略管理", Compass, 5, "维护复习和练习推荐条件"],
  ],
  统计与研究: [
    ["/admin/stats", "学习数据统计", ChartColumn, 5, "按课程汇总学习活动"],
    [
      "/admin/projects",
      "实验项目管理",
      FlaskConical,
      6,
      "管理实验分组与测验安排",
    ],
    ["/admin/export", "研究数据导出", Download, 6, "查看脱敏数据导出任务"],
  ],
  系统管理: [
    ["/admin/models", "AI 模型配置", Cpu, 2, "维护模型服务与调用参数"],
    ["/admin/usage", "API 调用统计", Activity, 2, "查看模型调用与失败情况"],
    ["/admin/logs", "系统运行日志", ScrollText, 2, "查看服务事件与异常"],
    ["/admin/settings", "系统设置", Settings, 2, "管理系统参数与启用状态"],
  ],
};
function collect(groups: Record<string, Entry[]>, management: boolean) {
  return Object.entries(groups).flatMap(([group, entries]) =>
    entries.map(([path, title, icon, phase, description]) => ({
      group,
      path,
      title,
      icon,
      phase,
      description,
      management,
    })),
  );
}
export const pages = [...collect(student, false), ...collect(admin, true)];
export type Page = (typeof pages)[number];
