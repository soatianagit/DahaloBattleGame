from ursina import *
from random import uniform, randint, choice

class Environment(Entity):
    def __init__(self, parent=None):
        super().__init__(parent=parent)

        # === SONS ===
        self.wind_sound = Audio('assets/sounds/ambient_wind.wav', loop=True, autoplay=True)
        self.cow_sound = Audio('assets/sounds/cow.wav', loop=False, autoplay=False)

        def random_cow_sound():
            if self.enabled:
                if randint(0, 1):
                    self.cow_sound.play()
                invoke(random_cow_sound, delay=randint(8, 20))  # relance aléatoire

        invoke(random_cow_sound, delay=randint(3, 10))


        self.ground = Entity(
            parent=self,
            model='plane',
            texture='assets/textures/ground.png',
            scale=(220, 1, 220),
            collider='box',
            texture_scale=(120, 120)
        )

        self.margin = 10
        self.enclosures = []
        self.animals = []
        self.buildings = []
        self.trees = []
        self.paths = []
        self.enclosure_patches = []

        used_positions = []

        def is_position_valid(x, z, min_distance=5):
            for px, pz in used_positions:
                if distance_2d((x, z), (px, pz)) < min_distance:
                    return False
            return True

        def distance_2d(a, b):
            return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5

        # Créer les enclos avec vaches
        for _ in range(6):
            enclosure_size_x = uniform(8, 14)
            enclosure_size_z = uniform(8, 14)

            for _ in range(30):
                pos_x = uniform(-45, 45)
                pos_z = uniform(-45, 45)
                if is_position_valid(pos_x, pos_z, min_distance=10):
                    used_positions.append((pos_x, pos_z))
                    break

            thickness = 0.3
            height = 2

            wall_front = Entity(parent=self, model='cube', texture='assets/textures/cloture.png',
                                color=color.brown, scale=(enclosure_size_x, height, thickness),
                                position=(pos_x, height / 2, pos_z - enclosure_size_z / 2), collider='box')
            wall_back = Entity(parent=self, model='cube', texture='assets/textures/cloture.png',
                               color=color.brown, scale=(enclosure_size_x, height, thickness),
                               position=(pos_x, height / 2, pos_z + enclosure_size_z / 2), collider='box')
            wall_left = Entity(parent=self, model='cube', texture='assets/textures/cloture.png',
                               color=color.brown, scale=(thickness, height, enclosure_size_z * 0.6),
                               position=(pos_x - enclosure_size_x / 2, height / 2, pos_z - enclosure_size_z * 0.2), collider='box')
            wall_right = Entity(parent=self, model='cube', texture='assets/textures/cloture.png',
                                color=color.brown, scale=(thickness, height, enclosure_size_z * 0.6),
                                position=(pos_x + enclosure_size_x / 2, height / 2, pos_z + enclosure_size_z * 0.2), collider='box')

            self.enclosures.extend([wall_front, wall_back, wall_left, wall_right])

            patch = Entity(
                parent=self,
                model='plane',
                texture='assets/textures/grass.jfif',
                scale=(enclosure_size_x, 1, enclosure_size_z),
                position=(pos_x, 0.01, pos_z),
                rotation=(0, 0, 0),  # facultatif, valeur par défaut
                collider=None  # facultatif mais recommandé si décoratif
            )
            self.enclosure_patches.append(patch)

            cow_positions = []
            for _ in range(randint(1, 2)):
                for _ in range(10):
                    offset_x = uniform(-2, 2)
                    offset_z = uniform(-2, 2)
                    candidate_pos = (offset_x, offset_z)
                    if all(distance_2d(candidate_pos, cp) > 2 for cp in cow_positions):
                        cow_positions.append(candidate_pos)
                        cow = Entity(
                            parent=self,
                            model='assets/models/Vache.glb',
                            texture='assets/textures/cow.png',
                            scale=1,
                            position=(pos_x + offset_x, 0, pos_z + offset_z),
                            rotation_y=uniform(0, 360),
                            collider='box'
                        )
                        self.animals.append(cow)
                        break

            sx = uniform(4, 6)
            sz = uniform(4, 6)
            sy = uniform(4, 6)
            b = Entity(
                parent=self,
                model='cube',
                texture='assets/textures/wall.png',
                color=color.rgb(randint(140, 200), randint(120, 160), randint(80, 120)),
                scale=(sx, sy, sz),
                position=(pos_x + uniform(-5, 5), sy / 2, pos_z + uniform(-5, 5)),
                collider='box'
            )
            self.buildings.append(b)

        for _ in range(randint(3, 4)):
            for _ in range(30):
                pos_x = uniform(-80, 80)
                pos_z = uniform(-80, 80)
                if is_position_valid(pos_x, pos_z, min_distance=12):
                    used_positions.append((pos_x, pos_z))
                    barn = Entity(
                        parent=self,
                        model='assets/models/barn.obj',
                        texture='assets/textures/wood.png',
                        scale=uniform(1.25, 1.75),
                        position=(pos_x, 0, pos_z),
                        rotation_y=uniform(0, 360),
                        collider='mesh'
                    )
                    self.buildings.append(barn)
                    break

        for _ in range(10):
            for _ in range(20):
                pos_x = uniform(-80, 80)
                pos_z = uniform(-80, 80)
                if is_position_valid(pos_x, pos_z, min_distance=6):
                    used_positions.append((pos_x, pos_z))
                    tree = Entity(
                        parent=self,
                        model='assets/models/tree.glb',
                        scale=uniform(0.8, 1.2),
                        position=(pos_x, 0, pos_z),
                        rotation_y=uniform(0, 360),
                        collider='mesh'
                    )
                    self.trees.append(tree)
                    break

        for _ in range(5):
            pos_x = uniform(-70, 70)
            pos_z = uniform(-70, 70)
            if is_position_valid(pos_x, pos_z, min_distance=5):
                used_positions.append((pos_x, pos_z))
                tree = Entity(
                    parent=self,
                    model='assets/models/tree2.glb',
                    scale=uniform(0.6, 1),
                    position=(pos_x, 0, pos_z),
                    rotation_y=uniform(0, 360)
                )
                self.trees.append(tree)

        # Chemins entre les bâtiments
        for i in range(len(self.buildings)):
            for j in range(i + 1, len(self.buildings)):
                if uniform(0, 1) < 0.3:
                    a = self.buildings[i].position
                    b = self.buildings[j].position
                    mid_x = (a.x + b.x) / 2
                    mid_z = (a.z + b.z) / 2
                    length = distance_2d((a.x, a.z), (b.x, b.z))
                    angle = math.degrees(math.atan2(b.x - a.x, b.z - a.z))
                    path = Entity(
                        parent=self,
                        model='cube',
                        texture='assets/textures/dirt_path.jpg',
                        scale=(1, 0.05, length),
                        position=(mid_x, 0.02, mid_z),
                        rotation_y=angle,
                        color=color.white33
                    )
                    self.paths.append(path)

    def get_ground(self):
        return self.ground
