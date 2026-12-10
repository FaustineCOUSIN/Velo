def main() -> int:
    """Point d'entrée déclaré dans pyproject.toml."""
    from velo.cli import main as cli_main

    return cli_main()
