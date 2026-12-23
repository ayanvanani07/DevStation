import {
  Activity,
  Bot,
  Box,
  Briefcase,
  Cpu,
  Database,
  FileText,
  FlaskConical,
  FolderGit2,
  GitBranch,
  Globe,
  HardDrive,
  LayoutDashboard,
  Layers,
  Play,
  Send,
  Settings,
  ShieldCheck,
  Terminal,
  Wrench,
  Workflow,
} from 'lucide-react';

export const NAVIGATION_SECTIONS = [
  {
    id: 'core',
    label: 'Workspace',
    items: [
      {
        id: 'overview',
        label: 'Overview',
        path: '/',
        icon: LayoutDashboard,
        phase: 1,
        implemented: true,
        description: 'Workspace health, runtime diagnostics, and active module readiness.',
      },
      {
        id: 'projects',
        label: 'Projects',
        path: '/projects',
        icon: FolderGit2,
        phase: 2,
        implemented: true,
        description: 'Register, inspect, browse, and manage local coding projects.',
      },
      {
        id: 'workspaces',
        label: 'Workspaces',
        path: '/workspaces',
        icon: Briefcase,
        phase: 2,
        implemented: true,
        description: 'Organize projects into logical workspaces and manage memberships.',
      },
      {
        id: 'environments',
        label: 'Environments',
        path: '/environment',
        icon: Layers,
        phase: 3,
        implemented: true,
        description: 'Inspect installed runtimes, package managers, and environment health.',
      },
    ],
  },
  {
    id: 'runtime',
    label: 'Build & Runtime',
    items: [
      {
        id: 'terminal',
        label: 'Terminal',
        path: '/terminal',
        icon: Terminal,
        phase: 4,
        implemented: true,
        description: 'Interactive ConPTY terminal sessions, profiles, presets, and redacted history.',
      },
      {
        id: 'servers',
        label: 'Local Servers',
        path: '/servers',
        icon: Play,
        phase: 4,
        implemented: true,
        description: 'Launch, stop, monitor local servers, server groups, health checks, and ports.',
      },
      {
        id: 'ports',
        label: 'Ports & Processes',
        path: '/ports',
        icon: Layers,
        phase: 4,
        implemented: true,
        description: 'Inspect active listening ports, resolve port conflicts, and manage owned processes.',
      },
      {
        id: 'git',
        label: 'Git',
        path: '/git',
        icon: GitBranch,
        phase: 5,
        implemented: true,
        description: 'Inspect branches, working trees, commits, and perform Git operations.',
      },
      {
        id: 'api',
        label: 'API Workbench',
        path: '/api-workbench',
        icon: Send,
        phase: 6,
        implemented: true,
        description: 'Construct HTTP requests, manage environments, and inspect responses.',
      },
      {
        id: 'databases',
        label: 'Databases',
        path: '/databases',
        icon: Database,
        phase: 7,
        implemented: true,
        description: 'Browse SQLite, PostgreSQL, and MySQL schemas and run queries.',
      },
    ],
  },
  {
    id: 'operations',
    label: 'Operations',
    items: [
      {
        id: 'hosting',
        label: 'Hosting & Deploys',
        path: '/hosting',
        icon: Globe,
        phase: 8,
        implemented: true,
        description: 'Connect Vercel, Netlify, and GitHub Pages to inspect projects and deployments.',
      },
      {
        id: 'docker',
        label: 'Docker',
        path: '/docker',
        icon: Box,
        phase: 9,
        implemented: true,
        description: 'Inspect containers, images, volumes, networks, Compose projects, and logs.',
      },
      {
        id: 'testing',
        label: 'Testing & Quality',
        path: '/quality',
        icon: FlaskConical,
        phase: 10,
        implemented: true,
        description: 'Detect project tools, execute tests, analyze coverage, lint, type check, and run quality profiles.',
      },
      {
        id: 'docs',
        label: 'Documentation',
        path: '/documentation',
        icon: FileText,
        phase: 11,
        implemented: true,
        description: 'Explore project docs, edit Markdown safely, generate templates, inspect OpenAPI specs, and manage code snippets.',
      },
      {
        id: 'utilities',
        label: 'Utilities',
        path: '/utilities',
        icon: Wrench,
        phase: 11,
        implemented: true,
        description: 'Local JSON, YAML, Base64, encoding, text diff, hashing, regex, timestamp, and JWT inspection utilities.',
      },
    ],
  },
  {
    id: 'system',
    label: 'System',
    items: [
      {
        id: 'automation',
        label: 'Automation',
        path: '/automation',
        icon: Workflow,
        phase: 12,
        implemented: true,
        description: 'Build, validate, dry-run, schedule, approve, and monitor multi-step developer workflows.',
      },
      {
        id: 'monitoring',
        label: 'System Monitor',
        path: '/monitoring',
        icon: Cpu,
        phase: 13,
        implemented: true,
        description: 'Track CPU, RAM, disk, network, and active runtime processes.',
      },
      {
        id: 'activity',
        label: 'Activity',
        path: '/activity',
        icon: Activity,
        phase: 13,
        implemented: true,
        description: 'Review operations history, warnings, and system notifications.',
      },
      {
        id: 'system-platform',
        label: 'Platform & Version',
        path: '/system',
        icon: ShieldCheck,
        phase: 15,
        implemented: true,
        description: 'Cross-platform adapters, system capability matrix, build metadata, and version governance.',
      },
      {
        id: 'settings',
        label: 'Settings',
        path: '/settings',
        icon: Settings,
        phase: 14,
        implemented: true,
        description: 'Manage Web Pairing, permissions, backups, security, and diagnostics.',
      },
      {
        id: 'assistant',
        label: 'AI Assistant',
        path: '/assistant',
        icon: Bot,
        phase: 21,
        implemented: true,
        description: 'Optional local/external AI developer assistant with project context and tool approvals.',
      },
    ],
  },
];

export const ALL_NAV_ITEMS = NAVIGATION_SECTIONS.flatMap((section) => section.items);

export function findNavItemByPath(pathname) {
  if (pathname.startsWith('/assistant')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'assistant') || ALL_NAV_ITEMS[0];
  }
  const exact = ALL_NAV_ITEMS.find((item) => item.path === pathname);
  if (exact) return exact;
  if (pathname.startsWith('/projects/')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'projects') || ALL_NAV_ITEMS[0];
  }
  if (pathname.startsWith('/workspaces/')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'workspaces') || ALL_NAV_ITEMS[0];
  }
  if (pathname.startsWith('/git/')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'git') || ALL_NAV_ITEMS[0];
  }
  if (pathname.startsWith('/api-workbench')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'api') || ALL_NAV_ITEMS[0];
  }
  if (pathname.startsWith('/databases')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'databases') || ALL_NAV_ITEMS[0];
  }
  if (pathname.startsWith('/hosting') || pathname.startsWith('/deployments')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'hosting') || ALL_NAV_ITEMS[0];
  }
  if (pathname.startsWith('/docker')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'docker') || ALL_NAV_ITEMS[0];
  }
  if (pathname.startsWith('/quality') || pathname.startsWith('/testing')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'testing') || ALL_NAV_ITEMS[0];
  }
  if (
    pathname.startsWith('/documentation') ||
    pathname.startsWith('/docs') ||
    pathname.startsWith('/snippets')
  ) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'docs') || ALL_NAV_ITEMS[0];
  }
  if (pathname.startsWith('/utilities')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'utilities') || ALL_NAV_ITEMS[0];
  }
  if (pathname.startsWith('/automation')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'automation') || ALL_NAV_ITEMS[0];
  }
  if (pathname.startsWith('/monitoring/activity') || pathname.startsWith('/activity')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'activity') || ALL_NAV_ITEMS[0];
  }
  if (pathname.startsWith('/monitoring')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'monitoring') || ALL_NAV_ITEMS[0];
  }
  if (pathname.startsWith('/system')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'system-platform') || ALL_NAV_ITEMS[0];
  }
  if (pathname.startsWith('/settings')) {
    return ALL_NAV_ITEMS.find((item) => item.id === 'settings') || ALL_NAV_ITEMS[0];
  }
  return ALL_NAV_ITEMS[0];
}

export { HardDrive };
