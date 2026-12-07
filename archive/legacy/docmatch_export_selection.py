"""Patch helper: satu sumber seleksi checkbox untuk seluruh isi PDF Catatan.

Modul ini TIDAK mengubah DocMatch.exe; integrasikan ke callback ekspor di source.
Dependensi: standard library Python 3.10+.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable, Mapping, TypeVar

T = TypeVar("T")


class ExportSelectionError(ValueError):
    """Pemilihan parameter tidak sah; ekspor wajib dihentikan."""


def _parameter_id(value: Any) -> str:
    """Normalisasi minimal ID stabil; jangan menggunakan kecocokan substring."""
    if value is None:
        raise ExportSelectionError("Baris PDF tidak memiliki parameter_id.")
    key = str(value).strip().casefold()
    if not key:
        raise ExportSelectionError("Ditemukan parameter_id kosong pada data ekspor.")
    return key


def _is_checked(value: Any) -> bool:
    """Terima BooleanVar/IntVar.get() serta bool/int/teks boolean eksplisit."""
    if hasattr(value, "get") and callable(value.get):
        value = value.get()
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized in {"1", "true", "yes", "on"}:
            return True
        if normalized in {"0", "false", "no", "off", ""}:
            return False
    raise ExportSelectionError(f"Status checkbox tidak sah: {value!r}")


@dataclass(frozen=True)
class SelectedParameters:
    """Snapshot pilihan user tepat saat tombol Ekspor PDF Catatan diklik."""

    ids: frozenset[str]

    def contains(self, parameter_id: Any) -> bool:
        return _parameter_id(parameter_id) in self.ids

    @property
    def count(self) -> int:
        return len(self.ids)


def snapshot_checked_parameters(checkboxes: Mapping[str, Any]) -> SelectedParameters:
    """Ambil hanya parameter tercentang; jangan pernah fallback ke SEMUA.

    checkboxes: {parameter_id_stabil: tk.BooleanVar() / bool / 0 / 1 / ...}
    Harus dipanggil dalam event handler Ekspor, BUKAN saat aplikasi dimulai.
    """
    if not checkboxes:
        raise ExportSelectionError(
            "Sumber checkbox Parameter Bandingkan tidak ditemukan. "
            "Ekspor dihentikan agar tidak salah menampilkan semua parameter."
        )
    checked: set[str] = set()
    seen: set[str] = set()
    for raw_key, var in checkboxes.items():
        key = _parameter_id(raw_key)
        if key in seen:
            raise ExportSelectionError(f"Duplikat ID parameter dalam checkbox: {raw_key!r}")
        seen.add(key)
        if _is_checked(var):
            checked.add(key)
    if not checked:
        raise ExportSelectionError(
            "Tidak ada parameter yang dicentang di Panel Pemeriksaan Tahap 1. "
            "Pilih minimal satu parameter sebelum Ekspor PDF Catatan."
        )
    return SelectedParameters(ids=frozenset(checked))


def filter_parameter_rows(
    rows: Iterable[T],
    selection: SelectedParameters,
    *,
    parameter_id_of: Callable[[T], Any],
    section_name: str,
) -> list[T]:
    """Kembalikan daftar baru, hanya item dengan ID parameter yang dicentang.

    Jika ada item tanpa identitas parameter, batalkan ekspor (fail closed),
    bukan diam-diam memasukkannya ke PDF. metadata/header nonparameter
    jangan dikirim sebagai rows; render secara terpisah.
    """
    result: list[T] = []
    for index, row in enumerate(rows):
        try:
            param_id = parameter_id_of(row)
            if selection.contains(param_id):
                result.append(row)
        except (KeyError, IndexError, AttributeError, TypeError, ExportSelectionError) as exc:
            raise ExportSelectionError(
                f"{section_name}: item ke-{index + 1} tidak memiliki "
                "parameter_id stabil; ekspor dibatalkan."
            ) from exc
    return result


def filter_export_sections(
    *,
    checkboxes: Mapping[str, Any],
    sections: Mapping[str, Iterable[T]],
    parameter_id_of: Mapping[str, Callable[[T], Any]],
) -> tuple[SelectedParameters, dict[str, list[T]]]:
    """Saring SEMUA sumber isi PDF dengan SATU snapshot checkbox yang sama.

    sections misalnya: 'hasil_banding', 'catatan', 'anotasi'.
    Setiap section wajib punya extractor parameter_id. Jangan memasukkan
    original PDF page objects / heading / footer dalam sections ini.
    """
    selection = snapshot_checked_parameters(checkboxes)
    if set(sections) != set(parameter_id_of):
        raise ExportSelectionError(
            "Seluruh bagian PDF wajib memiliki pengambil parameter_id "
            "(hasil perbandingan, catatan, dan anotasi)."
        )
    filtered = {
        name: filter_parameter_rows(
            rows, selection, parameter_id_of=parameter_id_of[name], section_name=name
        )
        for name, rows in sections.items()
    }
    return selection, filtered
