"""
3D model oluşturma modülü
Blender'da 3D yazıcı için uygun modeller oluşturur
"""

import bpy
import bmesh
from mathutils import Vector
from typing import Dict, Any

def create_model(
    context: bpy.types.Context,
    model_params: Dict[str, Any],
    scale: float,
    wall_thickness: float,
    infill_percentage: int,
    generate_support: bool
):
    """
    3D modeli Blender'da oluşturur
    
    Args:
        context: Blender context
        model_params: AI'dan gelen model parametreleri
        scale: Model ölçeği (cm)
        wall_thickness: Duvar kalınlığı (mm)
        infill_percentage: Dolgu yüzdesi
        generate_support: Destek yapısı oluşturulacak mı
    """
    
    # Mevcut seçimleri temizle
    bpy.ops.object.select_all(action='DESELECT')
    
    shape_type = model_params.get("shape_type", "box")
    dimensions = model_params.get("dimensions", {})
    
    # Boyutları al (cm'den Blender birimlerine çevir)
    width = dimensions.get("width", 5.0) * scale / 100.0
    height = dimensions.get("height", 5.0) * scale / 100.0
    depth = dimensions.get("depth", 5.0) * scale / 100.0
    
    # Şekil tipine göre model oluştur
    if shape_type == "box":
        obj = _create_box(width, height, depth, wall_thickness)
    elif shape_type == "cylinder":
        obj = _create_cylinder(width, height, wall_thickness)
    elif shape_type == "sphere":
        obj = _create_sphere(width, wall_thickness)
    else:
        # Custom shape - basit bir kutu oluştur
        obj = _create_box(width, height, depth, wall_thickness)
    
    # Objeyi seç ve aktif yap
    obj.select_set(True)
    context.view_layer.objects.active = obj
    
    # 3D yazıcı optimizasyonları
    _optimize_for_3d_print(obj, wall_thickness, infill_percentage)
    
    # Destek yapısı ekle
    if generate_support:
        _add_support_structure(obj, context)
    
    # Modeli orijine taşı
    obj.location = (0, 0, 0)
    
    # Viewport'u güncelle
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    
    return obj

def _create_box(width: float, height: float, depth: float, wall_thickness: float) -> bpy.types.Object:
    """İçi boş kutu oluşturur"""
    
    # Dış kutu
    bpy.ops.mesh.primitive_cube_add(size=1)
    outer_box = bpy.context.active_object
    outer_box.scale = (width / 2, depth / 2, height / 2)
    outer_box.name = "AI_Model_Outer"
    
    # İç kutu (duvarlar için)
    bpy.ops.mesh.primitive_cube_add(size=1)
    inner_box = bpy.context.active_object
    inner_scale = max(0.1, 1 - (wall_thickness / 10.0))
    inner_box.scale = (
        width / 2 * inner_scale,
        depth / 2 * inner_scale,
        height / 2 * inner_scale
    )
    inner_box.name = "AI_Model_Inner"
    
    # Boolean modifikatörü ile içi boşalt
    bool_mod = outer_box.modifiers.new(name="Boolean", type='BOOLEAN')
    bool_mod.operation = 'DIFFERENCE'
    bool_mod.object = inner_box
    bool_mod.solver = 'EXACT'
    
    # Boolean'ı uygula
    bpy.context.view_layer.objects.active = outer_box
    bpy.ops.object.modifier_apply(modifier="Boolean")
    
    # İç kutuyu sil
    bpy.data.objects.remove(inner_box, do_unlink=True)
    
    return outer_box

def _create_cylinder(radius: float, height: float, wall_thickness: float) -> bpy.types.Object:
    """İçi boş silindir oluşturur"""
    
    # Dış silindir
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32,
        radius=radius / 2,
        depth=height
    )
    outer_cyl = bpy.context.active_object
    outer_cyl.name = "AI_Model_Outer"
    
    # İç silindir
    inner_radius = max(0.1, radius / 2 - wall_thickness / 100.0)
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32,
        radius=inner_radius,
        depth=height * 1.1
    )
    inner_cyl = bpy.context.active_object
    inner_cyl.name = "AI_Model_Inner"
    
    # Boolean modifikatörü
    bool_mod = outer_cyl.modifiers.new(name="Boolean", type='BOOLEAN')
    bool_mod.operation = 'DIFFERENCE'
    bool_mod.object = inner_cyl
    bool_mod.solver = 'EXACT'
    
    # Boolean'ı uygula
    bpy.context.view_layer.objects.active = outer_cyl
    bpy.ops.object.modifier_apply(modifier="Boolean")
    
    # İç silindiri sil
    bpy.data.objects.remove(inner_cyl, do_unlink=True)
    
    return outer_cyl

def _create_sphere(radius: float, wall_thickness: float) -> bpy.types.Object:
    """İçi boş küre oluşturur"""
    
    # Dış küre
    bpy.ops.mesh.primitive_ico_sphere_add(
        subdivisions=2,
        radius=radius / 2
    )
    outer_sphere = bpy.context.active_object
    outer_sphere.name = "AI_Model_Outer"
    
    # İç küre
    inner_radius = max(0.1, radius / 2 - wall_thickness / 100.0)
    bpy.ops.mesh.primitive_ico_sphere_add(
        subdivisions=2,
        radius=inner_radius
    )
    inner_sphere = bpy.context.active_object
    inner_sphere.name = "AI_Model_Inner"
    
    # Boolean modifikatörü
    bool_mod = outer_sphere.modifiers.new(name="Boolean", type='BOOLEAN')
    bool_mod.operation = 'DIFFERENCE'
    bool_mod.object = inner_sphere
    bool_mod.solver = 'EXACT'
    
    # Boolean'ı uygula
    bpy.context.view_layer.objects.active = outer_sphere
    bpy.ops.object.modifier_apply(modifier="Boolean")
    
    # İç küreyi sil
    bpy.data.objects.remove(inner_sphere, do_unlink=True)
    
    return outer_sphere

def _optimize_for_3d_print(
    obj: bpy.types.Object,
    wall_thickness: float,
    infill_percentage: int,
):
    """Modeli 3D yazıcı için optimize eder"""
    
    # Mesh'i düzenle
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    
    # Tüm yüzleri seç
    bpy.ops.mesh.select_all(action='SELECT')
    
    # Normalleri dışa çevir
    bpy.ops.mesh.normals_make_consistent(inside=False)
    
    # Çift yüzleri kaldır
    bpy.ops.mesh.remove_doubles(threshold=0.0001)
    
    # Object mode'a dön
    bpy.ops.object.mode_set(mode='OBJECT')
    
    # Solidify modifikatörü ekle (duvar kalınlığı için)
    solidify = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = wall_thickness / 1000.0  # mm'den metreye çevir
    solidify.use_even_offset = True
    
    # Edge split ekle (keskin kenarlar için)
    edge_split = obj.modifiers.new(name="EdgeSplit", type='EDGE_SPLIT')
    edge_split.split_angle = 1.047  # 60 derece
    
    # Subdivision surface (isteğe bağlı)
    if infill_percentage > 50:
        subdiv = obj.modifiers.new(name="Subdivision", type='SUBDIVISION_SURFACE')
        subdiv.levels = 1

def _add_support_structure(obj: bpy.types.Object, context: bpy.types.Context):
    """Destek yapısı ekler"""
    
    # Basit bir destek yapısı - objenin altına küçük silindirler
    bbox = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    min_z = min(corner.z for corner in bbox)
    
    # 4 köşeye destek ekle
    support_positions = [
        (bbox[0].x, bbox[0].y, min_z),
        (bbox[3].x, bbox[3].y, min_z),
        (bbox[4].x, bbox[4].y, min_z),
        (bbox[7].x, bbox[7].y, min_z),
    ]
    
    supports = []
    for pos in support_positions:
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=8,
            radius=0.01,
            depth=0.05,
            location=pos
        )
        support = bpy.context.active_object
        support.name = "Support_Structure"
        supports.append(support)
    
    # Destekleri birleştir
    if len(supports) > 1:
        bpy.context.view_layer.objects.active = supports[0]
        for support in supports[1:]:
            support.select_set(True)
        bpy.ops.object.join()
    
    return supports[0] if supports else None

def import_model(
    context: bpy.types.Context,
    model_path: str,
    scale: float,
    wall_thickness: float,
    infill_percentage: int,
    generate_support: bool
):
    """
    AI'dan gelen 3D model dosyasını Blender'a import eder
    
    Args:
        context: Blender context
        model_path: Model dosyasının yolu (OBJ, GLB, STL)
        scale: Model ölçeği
        wall_thickness: Duvar kalınlığı
        infill_percentage: Dolgu yüzdesi
        generate_support: Destek yapısı ekle
    """
    
    # Mevcut seçimleri temizle
    bpy.ops.object.select_all(action='DESELECT')
    
    # Dosya uzantısına göre import et
    file_ext = model_path.lower().split('.')[-1]
    
    try:
        if file_ext == "obj":
            # Blender 3.0+ için yeni OBJ import operatörü
            try:
                bpy.ops.wm.obj_import(filepath=model_path)
            except AttributeError:
                # Eski Blender sürümleri için
                try:
                    bpy.ops.import_scene.obj(filepath=model_path)
                except:
                    # Manuel import
                    import bmesh
                    bm = bmesh.new()
                    bm.from_mesh(bpy.data.meshes.new("temp"))
                    # OBJ dosyasını manuel oku
                    with open(model_path, 'r') as f:
                        # Basit OBJ parser (sınırlı)
                        vertices = []
                        faces = []
                        for line in f:
                            if line.startswith('v '):
                                vertices.append([float(x) for x in line.split()[1:4]])
                            elif line.startswith('f '):
                                faces.append([int(x.split('/')[0])-1 for x in line.split()[1:]])
                        
                        # Mesh oluştur
                        mesh = bpy.data.meshes.new("AI_Model")
                        mesh.from_pydata(vertices, [], faces)
                        mesh.update()
                        obj = bpy.data.objects.new("AI_Generated_Model", mesh)
                        context.collection.objects.link(obj)
                        bpy.context.view_layer.objects.active = obj
                        obj.select_set(True)
                        return
                        
        elif file_ext == "glb" or file_ext == "gltf":
            bpy.ops.import_scene.gltf(filepath=model_path)
        elif file_ext == "stl":
            # Blender 3.0+ için yeni STL import
            try:
                bpy.ops.wm.stl_import(filepath=model_path)
            except AttributeError:
                # Eski sürümler için
                bpy.ops.import_mesh.stl(filepath=model_path)
        else:
            raise Exception(f"Desteklenmeyen dosya formatı: {file_ext}")
        
        # Import edilen objeleri al - farklı yöntemlerle dene
        imported_objects = []
        
        # Yöntem 1: Seçili objeler
        imported_objects = [obj for obj in bpy.context.selected_objects]
        
        # Yöntem 2: Eğer seçili obje yoksa, son eklenen objeleri al
        if not imported_objects:
            # Son eklenen objeleri bul (import işlemi sonrası)
            all_objects = list(context.scene.objects)
            # İsimlere göre filtrele veya tümünü al
            imported_objects = all_objects
        
        # Yöntem 3: Dosya adına göre bul
        if not imported_objects:
            file_name = os.path.basename(model_path).split('.')[0]
            imported_objects = [obj for obj in context.scene.objects if file_name.lower() in obj.name.lower()]
        
        # Yöntem 4: Mesh objelerini al
        if not imported_objects:
            imported_objects = [obj for obj in context.scene.objects if obj.type == 'MESH']
        
        if not imported_objects:
            # Son çare: Yeni bir obje oluştur ve dosyayı manuel yükle
            print("Uyarı: Import edilen obje bulunamadı, manuel import deneniyor...")
            # Bu durumda hata fırlat
            raise Exception(f"Model import edilemedi. Dosya yolu: {model_path}\nLütfen dosyanın var olduğundan ve geçerli bir 3D model formatı olduğundan emin olun.")
        
        # Tüm objeleri birleştir (eğer birden fazla varsa)
        if len(imported_objects) > 1:
            bpy.ops.object.select_all(action='DESELECT')
            bpy.context.view_layer.objects.active = imported_objects[0]
            for obj in imported_objects:
                obj.select_set(True)
            try:
                bpy.ops.object.join()
            except:
                # Join başarısız olursa, sadece ilk objeyi kullan
                print("Uyarı: Objeler birleştirilemedi, ilk obje kullanılıyor")
                bpy.ops.object.select_all(action='DESELECT')
                imported_objects[0].select_set(True)
                bpy.context.view_layer.objects.active = imported_objects[0]
        
        obj = bpy.context.active_object
        if not obj:
            obj = imported_objects[0]
            bpy.context.view_layer.objects.active = obj
        
        obj.name = "AI_Generated_Model"
        
        # Ölçeklendir
        obj.scale = (scale / 100.0, scale / 100.0, scale / 100.0)
        
        # Orijine taşı
        obj.location = (0, 0, 0)
        
        # Material ekle (şeffaflık sorununu çözmek için)
        if not obj.data.materials:
            # Yeni material oluştur
            mat = bpy.data.materials.new(name="AI_Model_Material")
            mat.use_nodes = True
            
            # Material ayarları
            mat.metallic = 0.5
            mat.roughness = 0.5
            mat.specular_intensity = 0.5
            
            # Shader node'larını ayarla
            if mat.node_tree:
                # Principled BSDF'yi bul
                principled = None
                for node in mat.node_tree.nodes:
                    if node.type == 'BSDF_PRINCIPLED':
                        principled = node
                        break
                
                if principled:
                    # Renk ayarla (beyaz)
                    principled.inputs['Base Color'].default_value = (0.8, 0.8, 0.8, 1.0)
                    # Şeffaflığı kapat
                    principled.inputs['Alpha'].default_value = 1.0
                    # Metallic ve Roughness
                    principled.inputs['Metallic'].default_value = 0.3
                    principled.inputs['Roughness'].default_value = 0.5
            
            # Material'i objeye ata
            obj.data.materials.append(mat)
            print(f"✅ Material eklendi: {mat.name}")
        
        # Objenin görünürlük ayarlarını kontrol et
        obj.hide_set(False)
        obj.hide_viewport = False
        obj.hide_render = False
        
        # Viewport shading ayarlarını düzelt
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        # Solid shading mode'a geç
                        space.shading.type = 'SOLID'
                        # Color mode'u material olarak ayarla
                        space.shading.color_type = 'MATERIAL'
                        print("✅ Viewport shading SOLID moduna ayarlandı")
        
        # 3D yazıcı optimizasyonları
        _optimize_for_3d_print(obj, wall_thickness, infill_percentage)
        
        # Destek yapısı ekle
        if generate_support:
            _add_support_structure(obj, context)
        
        # Seç ve görünür yap
        obj.select_set(True)
        context.view_layer.objects.active = obj
        
        # Objeyi kesinlikle görünür yap
        obj.hide_set(False)
        obj.hide_viewport = False
        obj.hide_render = False
        
        # Viewport'u güncelle
        bpy.context.view_layer.update()
        
        # Tüm objeleri görünür yap
        for scene_obj in context.scene.objects:
            scene_obj.hide_set(False)
            scene_obj.hide_viewport = False
        
        # Model dosyası yolunu konsola yazdır
        print(f"✅ Model başarıyla import edildi!")
        print(f"📁 Model dosyası: {model_path}")
        print(f"📦 Obje adı: {obj.name}")
        print(f"📍 Obje konumu: {obj.location}")
        print(f"📏 Obje ölçeği: {obj.scale}")
        
        # Kamerayı modeli gösterecek şekilde ayarla
        if context.scene.camera:
            # Modelin merkezini bul
            bbox = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
            center = sum(bbox, Vector()) / len(bbox)
            
            # Kamerayı modele doğru çevir
            camera = context.scene.camera
            camera.location = center + Vector((5, -5, 3))
            camera.rotation_euler = (1.1, 0, 0.785)
            
            # Kamerayı aktif yap
            for area in context.screen.areas:
                if area.type == 'VIEW_3D':
                    for space in area.spaces:
                        if space.type == 'VIEW_3D':
                            space.region_3d.view_perspective = 'CAMERA'
        
        # Frame seçili objeyi (modeli görünür yap) - farklı yöntemler dene
        try:
            # Yöntem 1: view_selected (daha yaygın)
            bpy.ops.view3d.view_selected()
            print("✅ Viewport modeli gösteriyor (view_selected)")
        except Exception as e:
            print(f"⚠️ view_selected başarısız: {e}")
            try:
                # Yöntem 2: view_all
                bpy.ops.view3d.view_all()
                print("✅ Viewport tüm objeleri gösteriyor (view_all)")
            except Exception as e2:
                print(f"⚠️ view_all başarısız: {e2}")
                # Yöntem 3: Manuel viewport ayarı
                for area in context.screen.areas:
                    if area.type == 'VIEW_3D':
                        for space in area.spaces:
                            if space.type == 'VIEW_3D':
                                # Viewport'u objeye odakla
                                if obj.bound_box:
                                    bbox = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
                                    center = sum(bbox, Vector()) / len(bbox)
                                    # Viewport kamerasını ayarla
                                    space.region_3d.view_location = center
                                    print("✅ Viewport manuel olarak ayarlandı")
        
        # Viewport'u zorla yenile
        for area in context.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()
                # Viewport'u güncelle
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        space.region_3d.update()
        
        # Objenin görünür olduğunu doğrula
        if obj.hide_viewport:
            print("⚠️ UYARI: Obje hala gizli! Manuel olarak görünür yapılıyor...")
            obj.hide_viewport = False
            obj.hide_set(False)
        
        # Material'ların görünür olduğundan emin ol
        for mat_slot in obj.material_slots:
            if mat_slot.material:
                mat_slot.material.use_backface_culling = False
                # Alpha blend mode'u kontrol et
                if hasattr(mat_slot.material, 'blend_method'):
                    mat_slot.material.blend_method = 'OPAQUE'  # Şeffaflığı kapat
                print(f"✅ Material ayarlandı: {mat_slot.material.name}")
        
        # Mesh'i güncelle
        obj.data.update()
        
        print(f"👁️ Obje görünürlük durumu: hide_viewport={obj.hide_viewport}, hide_set={obj.hide_get()}")
        print(f"📦 Material sayısı: {len(obj.data.materials)}")
        
    except Exception as e:
        raise Exception(f"Model import hatası: {str(e)}")

def optimize_for_3d_print(
    obj: bpy.types.Object,
    wall_thickness: float,
    infill_percentage: int,
    generate_support: bool
):
    """Mevcut objeyi 3D yazıcı için optimize eder"""
    
    _optimize_for_3d_print(obj, wall_thickness, infill_percentage)
    
    if generate_support:
        context = bpy.context
        _add_support_structure(obj, context)

