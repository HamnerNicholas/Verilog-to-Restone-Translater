import subprocess
import shutil
from pathlib import Path


def synthesize(
    input_file: str,
    top_module: str,
    output_file: str = "build/netlist.json"
) -> Path:

    input_path = Path(input_file)
    output_path = Path(output_file)

    # Verify that Yosys is installed.
    yosys = shutil.which("yowasp-yosys")

    if yosys is None:
        raise RuntimeError("YoWASP Yosys not found.")

    # Verify that the input file exists.
    if not input_path.is_file():
        raise FileNotFoundError(input_path)

    # Create the output directory if necessary.
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Define the synthesis process.
    script = f"""
        read_verilog "{input_path.as_posix()}"
        hierarchy -check -top {top_module}
        proc
        flatten -noscopeinfo
        opt
        techmap
        opt
        abc -g AND,OR,XOR
        clean
        check -assert
        write_json "{output_path.as_posix()}"
    """

    # Execute Yosys.
    result = subprocess.run(
        [yosys, "-p", script],
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Synthesis failed:\n"
            f"{result.stdout}\n"
            f"{result.stderr}"
        )

    if not output_path.is_file():
        raise RuntimeError("Netlist was not generated.")

    print("Synthesis completed successfully.")
    print(f"Netlist saved to: {output_path}")

    return output_path