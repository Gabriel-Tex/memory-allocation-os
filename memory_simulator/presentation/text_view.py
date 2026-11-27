"""Formatação textual de snapshots e estatísticas, sem alterar o núcleo."""

from ..core.model import MemoryState, Statistics


def format_stats(statistics: Statistics) -> str:
    """Formata as métricas com as unidades e duas casas do enunciado."""

    return "\n".join((
        "== Estatísticas ==",
        "Tamanho total: {} bytes".format(statistics.total_size),
        "Ocupado: {} bytes | Livre: {} bytes".format(statistics.occupied, statistics.free),
        "Buracos (fragmentação externa): {}".format(statistics.hole_count),
        "Maior buraco livre: {} bytes".format(statistics.largest_hole),
        "Uso efetivo: {:.2f}%".format(statistics.usage_percent),
    ))


def format_map(state: MemoryState, statistics: Statistics) -> str:
    """Mostra uso, IDs, blocos ativos e métricas de toda a memória.

    Cada trecho cobre no máximo 64 endereços. A largura da célula é a maior
    quantidade de dígitos de ID ativo, para que o ID inteiro ocupe a mesma
    coluna na linha física e na linha de identificadores.
    """

    active = tuple(block for block in state.blocks if block.id is not None)
    width = max((len(str(block.id)) for block in active), default=1)
    lines = ["Mapa de Memória ({} bytes)".format(state.total_size)]
    for start in range(0, state.total_size, 64):
        end = min(start + 64, state.total_size)
        usage_parts = []
        id_parts = []
        for block in state.blocks:
            overlap = max(0, min(block.end, end) - max(block.start, start))
            if not overlap:
                continue
            # A expansão acontece só na apresentação: os blocos seguem como
            # única fonte de verdade, sem vetor mutável adicional por byte.
            usage_parts.append(("#" if block.id is not None else ".").rjust(width) * overlap)
            id_parts.append((str(block.id) if block.id is not None else ".").rjust(width) * overlap)
        usage = "".join(usage_parts)
        identifiers = "".join(id_parts)
        if state.total_size > 64:
            lines.append("Endereços {}-{}:".format(start, end - 1))
        lines.extend(("-" * (len(usage) + 2), "[{}]".format(usage),
                      "[{}]".format(identifiers), "-" * (len(usage) + 2)))

    blocks = " | ".join(
        "[id={}] @{} +{}B (usado={}B)".format(block.id, block.start, block.size, block.size)
        for block in active
    ) or "nenhum"
    lines.append("Blocos ativos: {}".format(blocks))
    lines.append(format_stats(statistics))
    return "\n".join(lines)
