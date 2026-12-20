"""恢复指定编号区间的漫画下载。

用法: python recover.py <seq_min> <seq_max>
流程: 查出区间内的漫画 -> 清空其已下载章节记录 -> 逐本重新下载 -> 写 run_seq.txt
说明: 不触碰全站游标(download_info)，不影响日常爬取；由 recover.yml 工作流调用。
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import main
from database import ComicSQLiteDB


def recover(seq_min: int, seq_max: int):
    logger = main.logger
    logger.info("=" * 60)
    logger.info(f"=== 恢复编号 {seq_min} - {seq_max} 的漫画 ===")
    main.db = ComicSQLiteDB("./data/comic_spider.db")
    soft, hard = main.download_limits()
    logger.info("本次下载上限：软 %s / 硬 %s"
                % (main.format_size(soft) if soft else "不限制", main.format_size(hard) if hard else "不限制"))
    main.login()
    rows = main.db.get_comics_by_seq_range(seq_min, seq_max)
    if not rows:
        logger.error(f"编号 {seq_min}-{seq_max} 区间内没有找到任何漫画，请检查编号是否正确")
        return
    logger.info(f"待恢复 {len(rows)} 本漫画")
    thread_number = int(main.get_config(section="download", key="thread_number"))
    done, failed = 0, 0
    with ThreadPoolExecutor(max_workers=thread_number) as executor:
        for row in rows:
            # 清空章节记录与失败计数，强制全部章节重新下载
            main.db.clear_downloaded_episodes(row["comic_id"])
            main.db.clear_comic_failure(row["comic_id"])
            comic = {
                "_id": row["comic_id"],
                "title": row["title"] or "",
                "author": "",
                "categories": [],
            }
            try:
                result = main.download_comic(comic, executor)
            except Exception as e:
                result = f"exception: {e}"
            if result == "ok":
                done += 1
                logger.info(f"[{row['seq']}] {row['title']} 恢复完成")
            else:
                failed += 1
                logger.error(f"[{row['seq']}] {row['title']} 恢复未完成 -> {result}")
    seqs = sorted(main._downloaded_seqs)
    if seqs:
        with open("./run_seq.txt", "w", encoding="utf-8") as f:
            f.write(f"{seqs[0]} {seqs[-1]}\n")
        logger.info("恢复编号区间：%06d - %06d（成功%d本，未完成%d本）"
                    % (seqs[0], seqs[-1], done, failed))
    else:
        with open("./run_seq.txt", "w", encoding="utf-8") as f:
            f.write("0 0\n")
        logger.info("本次没有恢复任何漫画")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("用法: python recover.py <seq_min> <seq_max>")
        sys.exit(1)
    recover(int(sys.argv[1]), int(sys.argv[2]))
