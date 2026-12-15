"""Извлекает два поля профессиональных разработчиков из опроса 2024 года."""

import argparse
from pathlib import Path

import pandas as pd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="Путь к исходному CSV Stack Overflow")
    args = parser.parse_args()

    source = pd.read_csv(
        args.csv, usecols=["ResponseId", "MainBranch", "RemoteWork", "JobSat"]
    )
    if source["ResponseId"].hasnans or not source["ResponseId"].is_unique:
        raise ValueError("В исходнике должны быть уникальные номера анкет.")

    professionals = source.loc[
        source["MainBranch"].eq("I am a developer by profession"),
        ["RemoteWork", "JobSat"],
    ]
    output = Path(__file__).with_name("data") / "survey-2024-input.csv"
    output.parent.mkdir(exist_ok=True)
    professionals.to_csv(output, index=False)
    print(f"Сохранено {len(professionals):,} анкет в {output}")


if __name__ == "__main__":
    main()
