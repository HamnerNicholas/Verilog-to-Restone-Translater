from physical.layout import PhysicalLayout
from physical.io_labels import create_label
from export.structure_exporter import export_structure


def main():

    layout = PhysicalLayout(
        dimensions=(5, 3, 5)
    )

    create_label(
        layout,
        label="a[0]",
        direction="INPUT",
        x=2,
        z=2,
        rotation=0
    )

    export_structure(
        layout=layout,
        filename="build/test_io_label.nbt",
        reference_structure="sign.nbt"
    )


if __name__ == "__main__":
    main()