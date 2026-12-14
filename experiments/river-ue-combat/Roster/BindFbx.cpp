// Standalone FBX SDK utility. Input positions and normals are in reference world space.
#include <fbxsdk.h>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

namespace fs = std::filesystem;
using Links = std::unordered_map<std::string, FbxCluster*>;

static void check(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

static void poseNode(FbxPose* pose, FbxNode* node, const FbxAMatrix& global) {
    FbxMatrix matrix(global);
    check(pose->Add(node, matrix) >= 0, "Cannot add bind pose entry");
}

// Copy properties only. No graph connections to the old geometry, rig wrapper or animation.
static void bones(FbxNode* src, FbxNode* parent, FbxScene* dst, FbxSkin* skin,
                  FbxPose* pose, Links& links) {
    if (auto* original = src->GetSkeleton()) {
        auto* node = FbxNode::Create(dst, src->GetName());
        static_cast<FbxObject*>(node)->Copy(*src);
        auto* attr = FbxSkeleton::Create(dst, src->GetName());
        attr->SetSkeletonType(original->GetSkeletonType());
        attr->Size.Set(original->Size.Get());
        node->SetNodeAttribute(attr);
        parent->AddChild(node);
        const FbxAMatrix global = src->EvaluateGlobalTransform(FBXSDK_TIME_INFINITE);
        const auto& rebuilt = node->EvaluateGlobalTransform();
        for (int r = 0; r < 4; ++r)
            for (int c = 0; c < 4; ++c)
                check(std::abs(global.Get(r,c) - rebuilt.Get(r,c)) < 1e-6,
                      "Non-identity wrapper or changed bone transform");
        auto* link = FbxCluster::Create(dst, "");
        check(links.emplace(node->GetName(), link).second, "Duplicate reference bone");
        link->SetLink(node);
        link->SetLinkMode(FbxCluster::eNormalize);
        FbxAMatrix identity;
        identity.SetIdentity();
        link->SetTransformMatrix(identity);
        link->SetTransformLinkMatrix(global);
        skin->AddCluster(link);
        poseNode(pose, node, global);
        parent = node;
    }
    for (int i = 0; i < src->GetChildCount(); ++i)
        bones(src->GetChild(i), parent, dst, skin, pose, links);
}

static void geometry(std::istream& in, FbxScene* scene, FbxNode* node, const Links& links) {
    int nv, nt, nm;
    check((in >> nv >> nt >> nm) && nv > 0 && nt > 0 && nm > 0 && nt <= INT_MAX / 3,
          "Invalid mesh header");
    auto* mesh = node->GetMesh();
    mesh->InitControlPoints(nv);
    std::vector<std::pair<FbxCluster*, double>> weights;
    for (int i = 0; i < nv; ++i) {
        double x,y,z;
        int n;
        check((in >> x >> y >> z >> n) && n > 0 && n <= int(links.size()), "Invalid vertex");
        mesh->GetControlPoints()[i] = FbxVector4(x,y,z);
        weights.clear();
        double sum = 0;
        for (int j = 0; j < n; ++j) {
            std::string name;
            double w;
            check((in >> name >> w) && w >= 0, "Invalid influence");
            auto it = links.find(name);
            check(it != links.end(), "Unknown bone");
            if (w > 0) weights.emplace_back(it->second, w);
            sum += w;
        }
        check(sum > 0 && std::isfinite(sum), "Invalid weight sum");
        for (auto [link, weight] : weights) link->AddControlPointIndex(i, weight / sum);
    }
    for (int i = 1; i <= nm; ++i) {
        const auto name = (i < 10 ? "p0" : "p") + std::to_string(i);
        node->AddMaterial(FbxSurfacePhong::Create(scene, name.c_str()));
    }
    auto* materials = mesh->CreateElementMaterial();
    materials->SetMappingMode(FbxLayerElement::eByPolygon);
    materials->SetReferenceMode(FbxLayerElement::eIndexToDirect);
    auto* normals = mesh->CreateElementNormal();
    normals->SetMappingMode(FbxLayerElement::eByPolygonVertex);
    normals->SetReferenceMode(FbxLayerElement::eDirect);
    auto* uv = mesh->CreateElementUV("UVMap");
    uv->SetMappingMode(FbxLayerElement::eByPolygonVertex);
    uv->SetReferenceMode(FbxLayerElement::eIndexToDirect);
    for (int i = 0; i < nt; ++i) {
        int slot;
        check((in >> slot) && slot >= 0 && slot < nm, "Invalid material index");
        mesh->BeginPolygon(slot, -1, -1, false);
        for (int k = 0; k < 3; ++k) {
            int v;
            double x,y,z,u,t;
            check((in >> v >> x >> y >> z >> u >> t) && v >= 0 && v < nv, "Invalid corner");
            normals->GetDirectArray().Add(FbxVector4(x,y,z,0));
            int index = uv->GetDirectArray().Add(FbxVector2(u,t));
            mesh->AddPolygon(v, index);
        }
        mesh->EndPolygon();
    }
    check((in >> std::ws).eof(), "Unexpected trailing mesh data");
    check(materials->GetIndexArray().GetCount() == nt && uv->GetIndexArray().GetCount() == 3*nt,
          "Missing material or UV indices");
}

static void bindMesh(FbxManager* manager, const char* ref, const char* input, const char* output) {
    std::ifstream in(fs::u8path(input), std::ios::binary);
    check(in.good(), "Cannot open mesh text");
    if (fs::exists(fs::u8path(output)))
        check(!fs::equivalent(fs::u8path(output), fs::u8path(ref)) &&
              !fs::equivalent(fs::u8path(output), fs::u8path(input)), "Cannot overwrite input");
    auto* source = FbxScene::Create(manager, "Reference");
    auto* reader = FbxImporter::Create(manager, "");
    check(reader->Initialize(ref) && reader->Import(source), "Cannot import reference");
    reader->Destroy();
    auto* scene = FbxScene::Create(manager, "Roster");
    scene->GetGlobalSettings().SetAxisSystem(source->GetGlobalSettings().GetAxisSystem());
    scene->GetGlobalSettings().SetSystemUnit(source->GetGlobalSettings().GetSystemUnit());
    auto* pose = FbxPose::Create(scene, "BindPose");
    pose->SetIsBindPose(true);
    auto* skin = FbxSkin::Create(scene, "Skin");
    Links links;
    auto* root = scene->GetRootNode();
    bones(source->GetRootNode(), root, scene, skin, pose, links);
    check(root->GetChildCount() == 1, "Expected one skeleton root");
    auto* node = FbxNode::Create(scene, "Mesh");
    root->AddChild(node);
    auto* mesh = FbxMesh::Create(scene, "Mesh");
    node->SetNodeAttribute(mesh);
    geometry(in, scene, node, links);
    mesh->AddDeformer(skin);
    poseNode(pose, node, node->EvaluateGlobalTransform());
    scene->AddPose(pose);
    auto* writer = FbxExporter::Create(manager, "");
    int binary = manager->GetIOPluginRegistry()->GetNativeWriterFormat();
    check(writer->Initialize(output, binary) && writer->Export(scene), "Cannot export binary FBX");
    writer->Destroy();
    std::printf("OK: %d bones, %d vertices, %d triangles, %d materials\n",
                skin->GetClusterCount(), mesh->GetControlPointsCount(), mesh->GetPolygonCount(), node->GetMaterialCount());
}

int main(int argc, char** argv) {
    if (argc != 4) {
        std::fprintf(stderr, "Usage: binder.exe reference.fbx mesh.txt result.fbx\n");
        return 2;
    }
    auto* manager = FbxManager::Create();
    if (!manager) return 1;
    int status = 0;
    try {
        bindMesh(manager, argv[1], argv[2], argv[3]);
    } catch (const std::exception& error) {
        std::fprintf(stderr, "Binder: %s\n", error.what());
        status = 1;
    }
    manager->Destroy();
    return status;
}
