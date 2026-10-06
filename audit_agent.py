import os
import ast
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
TARGET_DIRS = ["agent", "scripts", "visuals"]

def get_python_files(base_path, target_dirs):
    files = []
    for d in target_dirs:
        dir_path = base_path / d
        if dir_path.exists():
            files.extend(dir_path.glob("*.py"))
    return files

def extract_imports_and_calls(file_path):
    imports = []
    from_imports = []
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            node = ast.parse(f.read(), filename=str(file_path))
            
        for n in ast.walk(node):
            if isinstance(n, ast.Import):
                for alias in n.names:
                    imports.append(alias.name)
            elif isinstance(n, ast.ImportFrom):
                if n.module:
                    from_imports.append(n.module)
    except Exception as e:
        return {"error": str(e)}

    return {
        "imports": sorted(list(set(imports))),
        "from_imports": sorted(list(set(from_imports)))
    }

def main():
    print("=" * 60)
    print("INSPECTING PROJECT STRUCTURE & DEPENDENCIES")
    print("=" * 60)
    
    py_files = get_python_files(BASE_DIR, TARGET_DIRS)
    file_map = {f.name: f for f in py_files}
    
    audit_results = {}
    
    for f in py_files:
        rel_path = f.relative_to(BASE_DIR)
        size_kb = round(f.stat().st_size / 1024, 2)
        parsed = extract_imports_and_calls(f)
        
        # Check internal project imports
        internal_refs = []
        for imp in parsed.get("imports", []) + parsed.get("from_imports", []):
            base_module = imp.split(".")[0]
            if f"{base_module}.py" in file_map:
                internal_refs.append(f"{base_module}.py")
                
        audit_results[str(rel_path)] = {
            "size_kb": size_kb,
            "internal_dependencies": internal_refs,
            "all_imports": parsed.get("imports", []),
            "all_from_imports": parsed.get("from_imports", [])
        }
        
    print(f"Total Python files found in {TARGET_DIRS}: {len(py_files)}\n")
    for file_name, meta in audit_results.items():
        print(f"File: {file_name} ({meta['size_kb']} KB)")
        if meta["internal_dependencies"]:
            print(f"  └── Directly links to: {', '.join(meta['internal_dependencies'])}")
        else:
            print("  └── Standalone script (no internal project module imports)")
            
    output_path = BASE_DIR / "logs" / "project_dependency_audit.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(audit_results, f, indent=4)
        
    print("\n" + "=" * 60)
    print(f"Full dependency audit saved to: {output_path}")
    print("=" * 60)

if __name__ == "__main__":
    main()