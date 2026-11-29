"""KAGGLE-01: отбор соревнований по метаданным и выгрузка подач для пилота или теста из таблиц Meta Kaggle.
Данные Meta Kaggle в репозиторий не кладутся: каталог с Competitions.csv, Teams.csv, Submissions.csv передаётся аргументом.
Отбор соревнований идёт только по метаданным (исходы не читаются):
  есть таблица лидеров; открытая часть теста строго между 0 и 100 %; команд не меньше 100; срок окончания раньше 01.06.2026; известно, что лучше — больше или меньше;
  основной блок — разделы Featured, Research, Recruitment, Playground; дополнительный блок — Community.
Разбиение: пилот — номер соревнования делится на 5; тест — остальные. Пилот в тест не входит.
  python3 kg_extract.py <каталог данных> meta          → competitions_split.json (только метаданные)
  python3 kg_extract.py <каталог данных> pilot|test    → <каталог данных>/extract_<pilot|test>.pkl (вне репозитория)"""
import json, os, sys, hashlib
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); D, mode = sys.argv[1], sys.argv[2]
MAIN = ('Featured', 'Research', 'Recruitment', 'Playground'); MIN_TEAMS = 100

def competitions():
    cols = ['Id', 'Slug', 'HostSegmentTitle', 'EnabledDate', 'DeadlineDate', 'HasLeaderboard', 'LeaderboardPercentage', 'EvaluationAlgorithmAbbreviation', 'EvaluationAlgorithmIsMax',
            'MaxDailySubmissions', 'NumScoredSubmissions', 'TotalTeams', 'TotalSubmissions']
    c = pd.read_csv(os.path.join(D, 'Competitions.csv'), usecols=cols); c['dl'] = pd.to_datetime(c['DeadlineDate'], errors='coerce')
    ok = (c.HasLeaderboard == True) & (c.LeaderboardPercentage > 0) & (c.LeaderboardPercentage < 100) & (c.TotalTeams >= MIN_TEAMS) & (c.dl < '2026-06-01') & c.EvaluationAlgorithmIsMax.notna()
    c = c[ok & c.HostSegmentTitle.isin(MAIN + ('Community',))].copy()
    c['block'] = np.where(c.HostSegmentTitle.isin(MAIN), 'main', 'community'); c['split'] = np.where(c.Id % 5 == 0, 'pilot', 'test')
    return c

if __name__ == '__main__':
    c = competitions()
    if mode == 'meta':
        sha = lambda f: hashlib.sha256(open(os.path.join(D, f), 'rb').read()).hexdigest()[:16]
        out = dict(note='отбор и разбиение соревнований по метаданным; исходы не читались', files={f: sha(f) for f in ('Competitions.csv', 'Teams.csv', 'Submissions.csv')},
                   counts={f'{b}_{s}': int(((c.block == b) & (c.split == s)).sum()) for b in ('main', 'community') for s in ('pilot', 'test')},
                   competitions=[dict(id=int(r.Id), slug=r.Slug, segment=r.HostSegmentTitle, block=r.block, split=r.split, deadline=str(r.dl)[:10], public_percent=float(r.LeaderboardPercentage),
                                      metric=str(r.EvaluationAlgorithmAbbreviation), higher_is_better=bool(r.EvaluationAlgorithmIsMax), max_daily=None if pd.isna(r.MaxDailySubmissions) else int(r.MaxDailySubmissions),
                                      final_picks=None if pd.isna(r.NumScoredSubmissions) else int(r.NumScoredSubmissions), teams=int(r.TotalTeams), submissions=int(r.TotalSubmissions)) for r in c.itertuples()])
        json.dump(out, open(os.path.join(H, 'competitions_split.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0); print(out['counts'], out['files']); sys.exit(0)
    assert mode in ('pilot', 'test')
    ids = set(c[c.split == mode].Id)
    t = pd.read_csv(os.path.join(D, 'Teams.csv'), usecols=['Id', 'CompetitionId', 'PublicLeaderboardSubmissionId', 'PrivateLeaderboardSubmissionId', 'PublicLeaderboardRank', 'PrivateLeaderboardRank', 'IsBenchmark'])
    t = t[t.CompetitionId.isin(ids)].rename(columns={'Id': 'TeamId'}); team_comp = t.set_index('TeamId')['CompetitionId']
    parts = []; n = 0
    use = ['Id', 'TeamId', 'SubmissionDate', 'IsAfterDeadline', 'IsSelected', 'PublicScoreFullPrecision', 'PrivateScoreFullPrecision']
    for ch in pd.read_csv(os.path.join(D, 'Submissions.csv'), usecols=use, dtype=str, chunksize=2_000_000):      # всё читается строками: в счётах встречается нечисловое
        n += len(ch); ch['TeamId'] = pd.to_numeric(ch['TeamId'], errors='coerce'); ch = ch[ch.TeamId.isin(team_comp.index)]
        if len(ch):
            ch = ch.assign(CompetitionId=ch.TeamId.map(team_comp).astype('int64'), TeamId=ch.TeamId.astype('int64'), Id=pd.to_numeric(ch['Id'], errors='coerce').astype('int64'),
                           pub=pd.to_numeric(ch['PublicScoreFullPrecision'], errors='coerce'), priv=pd.to_numeric(ch['PrivateScoreFullPrecision'], errors='coerce'),
                           after=ch['IsAfterDeadline'].str.lower().eq('true'), selected=ch['IsSelected'].str.lower().eq('true'), date=pd.to_datetime(ch['SubmissionDate'], errors='coerce'))
            parts.append(ch[['Id', 'TeamId', 'CompetitionId', 'date', 'after', 'selected', 'pub', 'priv']])
    s = pd.concat(parts, ignore_index=True)
    pd.to_pickle(dict(teams=t, subs=s), os.path.join(D, f'extract_{mode}.pkl'))
    print(f'{mode}: соревнований {len(ids)}, команд {len(t)}, подач {len(s)} из {n} просмотренных строк')
