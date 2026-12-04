import nbtlib

structure = nbtlib.load(
    "build/adder_16bit.nbt"
)

palette = structure["palette"]

sign_states = set()

print("SIGN PALETTE ENTRIES")

for index, state in enumerate(palette):

    block_type = str(
        state.get("id", state.get("Name", ""))
    )

    if "sign" in block_type:

        sign_states.add(index)

        print(f"Index: {index}")
        print(state.snbt(indent=4))

print("\nSIGN BLOCK ENTRIES")

signs = []

for block in structure["blocks"]:

    if int(block["state"]) in sign_states:

        signs.append(block)

print(f"Total signs: {len(signs)}")

if signs:

    print("\nFIRST SIGN")
    print(signs[0].snbt(indent=4))

print("\nSIGN POSITIONS")

for sign in signs:

    print(tuple(int(v) for v in sign["pos"]))