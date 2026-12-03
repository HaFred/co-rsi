"""Reusable seed partitions and prepared-task contract for local games."""


class GameBenchmark:
    """Declare game-specific metrics/identities and implement grade/aggregate.

    Agent-visible self-validation is development data. Only formal validation
    selects candidates; final Test remains outside optimization feedback.
    """
    training_seeds = (17,)
    validation_seeds = (101, 211, 307)
    test_seeds = (1009,)
    self_validation_seed = 17
    test_players = ()

    @classmethod
    def training_seed(cls, round_index):
        return 17001 + round_index

    @classmethod
    def seed_sets(cls, overrides=None):
        """Validate explicit lists; list length determines each split's size."""
        result = dict(train=list(cls.training_seeds), val=list(cls.validation_seeds),
                      test=list(cls.test_seeds))
        if overrides is not None:
            if not isinstance(overrides, dict) or set(overrides) - set(result):
                raise ValueError('seed_sets supports only train, val and test')
            result.update(overrides)
        for seeds in result.values():
            if not isinstance(seeds, list) or not seeds:
                raise ValueError('Each seed set must be a nonempty list of distinct uint32 seeds')
            if (any(type(s) is not int or not 0 <= s < 2**32 for s in seeds)
                or len(seeds) != len(set(seeds))):
                raise ValueError('Each seed set must be a nonempty list of distinct uint32 seeds')
        if any(set(result[a]) & set(result[b]) for a, b in [('train', 'val'), ('train', 'test'), ('val', 'test')]):
            raise ValueError('Train, Validation and Test seed sets must be disjoint')
        if cls.self_validation_seed in result['val'] + result['test']:
            raise ValueError('Public self-validation seed cannot be a formal holdout')
        return result

    @classmethod
    def normalize_game_config(cls, config, normalizer):
        config = dict(config)
        seeds = config.pop('seed_sets', None)
        rules = normalizer(config)
        if seeds is not None:
            rules = dict(rules, seed_sets=cls.seed_sets(seeds))
        return rules

    @classmethod
    def prepare_configured(cls, game_id, version, config, normalizer):
        config = dict(config)
        seeds = config.pop('seed_sets', None)
        return cls.prepare_game(game_id, version, normalizer(config), seed_sets=seeds)

    @classmethod
    def prepare_game(cls, game_id, version, rules, *, seed_sets=None):
        partitions = cls.seed_sets(seed_sets).items()
        tasks = [dict(
            task_id=f'{game_id}-{split}-{seed}', content_id=f'{version}-{split}-{seed}',
            split=split, public_input=dict(seed=seed, rules=rules))
            for split, seeds in partitions for seed in seeds]
        if cls.test_players:
            import random
            order = list(cls.test_players)
            random.Random(17).shuffle(order)
            expanded = []
            for task in tasks:
                if task['split'] != 'test':
                    expanded.append(task)
                    continue
                for seat in range(len(order)):
                    expanded.append(dict(task, task_id=task['task_id'] + f'@seat-{seat}',
                        content_id=task['content_id'] + f'@seat-{seat}', public_input=dict(
                            task['public_input'], optimization_group=dict(seed=17,
                                order=order[seat:] + order[:seat]))))
            tasks = expanded
        return dict(schema_version=1, tasks=tasks,
            public_artifacts=[], private_artifacts=[], conditions=dict(
                grader_id=cls.grader_id, runtime_id=cls.runtime_id,
                metrics=cls.metrics, failure_scores=cls.failure_scores,
                execution=dict(rules=rules), grading={}))
