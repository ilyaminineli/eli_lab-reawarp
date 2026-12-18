"""CLI for creating and rendering HIRO/Reawarp vocal-production sessions."""

from __future__ import annotations

import argparse
from pathlib import Path

from reawarp.composition.director import STRUCTURES
from reawarp.score.hiro import load_hiro_interchange
from reawarp.vocal_production import VocalProductionSession


_REGENERATABLE_STEMS = (
    "kick",
    "snare",
    "hats",
    "synthetic_break",
    "melody",
    "noise_texture",
    "ambience",
    "sample_break",
)


def _seed(value: str | None) -> int | str | None:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return value


def _add_render_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--vocal-audio", type=Path, help="pre-rendered UTAU/OpenUtau WAV")
    parser.add_argument("--no-midi", action="store_true", help="do not export the symbolic MIDI")
    parser.add_argument("--no-stems", action="store_true", help="do not write individual WAV stems")
    parser.add_argument("--no-master", action="store_true", help="do not write master.wav")


def _render(session: VocalProductionSession, args: argparse.Namespace) -> None:
    project = session.render_project(
        args.output_dir,
        vocal_audio_path=args.vocal_audio,
        include_midi=not args.no_midi,
        include_stems=not args.no_stems,
        include_master=not args.no_master,
    )
    print(f"Rendered {len(project.score.events)} score events into {Path(args.output_dir).resolve()}")
    print(f"Stems: {', '.join(project.stems)}")
    if args.vocal_audio is None:
        print("No vocal WAV supplied: Japanese vocals remain symbolic in score.json/MIDI.")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reawarp-vocal-production",
        description=(
            "Develop Reawarp accompaniment around an immutable HIRO Japanese "
            "vocal composition."
        ),
    )
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create", help="import HIRO and create a locked session")
    create.add_argument("hiro_score", type=Path)
    create.add_argument("--session", type=Path, required=True)
    create.set_defaults(handler=_create)

    develop = commands.add_parser("develop", help="generate or regenerate accompaniment")
    develop.add_argument("session", type=Path)
    develop.add_argument("--output", type=Path, required=True)
    develop.add_argument("--seed")
    develop.add_argument("--structure", choices=sorted(STRUCTURES))
    develop.add_argument("--variation", type=int, default=1)
    develop.add_argument("--regenerate", choices=_REGENERATABLE_STEMS)
    develop.add_argument(
        "--counterline",
        choices=("answer_gaps", "support", "off"),
        default="answer_gaps",
        help="how Reawarp melody behaves around HIRO vocal phrases",
    )
    develop.add_argument("--no-key-follow", action="store_true")
    develop.set_defaults(handler=_develop)

    revise = commands.add_parser(
        "revise",
        help="explicitly accept an edited/re-exported HIRO vocal score",
    )
    revise.add_argument("session", type=Path)
    revise.add_argument("hiro_score", type=Path)
    revise.add_argument("--output", type=Path, required=True)
    revise.add_argument(
        "--confirm-vocal-edit",
        action="store_true",
        help="required: replace the locked source and invalidate old accompaniment",
    )
    revise.add_argument("--reason", default="explicit HIRO vocal revision")
    revise.set_defaults(handler=_revise)

    render = commands.add_parser("render", help="render a completed vocal-production session")
    render.add_argument("session", type=Path)
    render.add_argument("--output-dir", type=Path, required=True)
    _add_render_flags(render)
    render.set_defaults(handler=_render_command)

    build = commands.add_parser(
        "build",
        help="create a HIRO session, generate accompaniment, and render it in one command",
    )
    build.add_argument("hiro_score", type=Path)
    build.add_argument("--session", type=Path, required=True)
    build.add_argument("--output-dir", type=Path, required=True)
    build.add_argument("--seed")
    build.add_argument("--structure", choices=sorted(STRUCTURES))
    build.add_argument("--variation", type=int, default=1)
    build.add_argument("--regenerate", choices=_REGENERATABLE_STEMS)
    build.add_argument(
        "--counterline",
        choices=("answer_gaps", "support", "off"),
        default="answer_gaps",
    )
    build.add_argument("--no-key-follow", action="store_true")
    _add_render_flags(build)
    build.set_defaults(handler=_build)
    return parser


def _create(args: argparse.Namespace) -> None:
    session = VocalProductionSession.from_hiro_file(args.hiro_score)
    session.save(args.session)
    print(
        f"Locked {len(session.vocal_score.events)} HIRO vocal notes "
        f"to {Path(args.session).resolve()}"
    )
    print(f"Vocal fingerprint: {session.vocal_fingerprint}")


def _develop(args: argparse.Namespace) -> None:
    session = VocalProductionSession.load(args.session)
    developed = session.with_accompaniment(
        seed=_seed(args.seed),
        structure=args.structure,
        variation=args.variation,
        regenerate=args.regenerate,
        counterline_policy=args.counterline,
        follow_vocal_key=not args.no_key_follow,
    )
    developed.save(args.output)
    accompaniment = developed.accompaniment_score
    print(
        f"Generated {len(accompaniment.events) if accompaniment else 0} accompaniment "
        f"events; HIRO fingerprint unchanged: {developed.verify_vocal_lock()}"
    )
    print(f"Saved session: {Path(args.output).resolve()}")


def _revise(args: argparse.Namespace) -> None:
    session = VocalProductionSession.load(args.session)
    edited_score = load_hiro_interchange(args.hiro_score)
    revised = session.accept_vocal_revision(
        edited_score,
        confirm_vocal_edit=args.confirm_vocal_edit,
        reason=args.reason,
    )
    revised.save(args.output)
    print("Accepted explicit HIRO vocal revision; prior accompaniment was invalidated.")
    print(f"New vocal fingerprint: {revised.vocal_fingerprint}")
    print(f"Saved session: {Path(args.output).resolve()}")


def _render_command(args: argparse.Namespace) -> None:
    _render(VocalProductionSession.load(args.session), args)


def _build(args: argparse.Namespace) -> None:
    session = VocalProductionSession.from_hiro_file(args.hiro_score)
    session = session.with_accompaniment(
        seed=_seed(args.seed),
        structure=args.structure,
        variation=args.variation,
        regenerate=args.regenerate,
        counterline_policy=args.counterline,
        follow_vocal_key=not args.no_key_follow,
    )
    session.save(args.session)
    print(f"Saved vocal-production session: {Path(args.session).resolve()}")
    _render(session, args)


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
