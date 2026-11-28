import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const projectRoot = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "..",
);
const packageScript = path.join(projectRoot, "scripts", "package_plugin.py");

const pythonCommands = process.env.PYTHON
  ? [[process.env.PYTHON, []]]
  : process.platform === "win32"
    ? [
        ["py", ["-3"]],
        ["python", []],
      ]
    : [
        ["python3", []],
        ["python", []],
      ];

for (const [command, args] of pythonCommands) {
  const result = spawnSync(command, [...args, packageScript], {
    cwd: projectRoot,
    stdio: "inherit",
  });

  if (result.error?.code === "ENOENT") {
    continue;
  }
  if (result.error) {
    throw result.error;
  }

  process.exitCode = result.status ?? 1;
  break;
}

if (process.exitCode === undefined) {
  console.error(
    "Python 3 was not found. Install Python 3 or set the PYTHON environment variable.",
  );
  process.exitCode = 1;
}
